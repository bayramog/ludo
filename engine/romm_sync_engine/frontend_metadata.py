"""One-way, field-owned gamelist export; no frontend data is sent to RomM."""
import base64
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import posixpath
import re
import stat
import tempfile
import uuid
import xml.etree.ElementTree as ET

from .process_lock import ProcessLock


FIELDS = frozenset(('name', 'desc', 'rating', 'releasedate', 'developer',
                    'publisher', 'genre', 'players', 'image', 'thumbnail',
                    'video', 'marquee'))
MEDIA = frozenset(('image', 'thumbnail', 'video', 'marquee'))
SCHEMA = 1


class ExportConflict(RuntimeError):
    """An export must be re-previewed or explicitly recovered."""


def _json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, indent=2).encode('utf-8')


def _hash(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def _read(path):
    try:
        info = path.lstat()
        if (stat.S_ISLNK(info.st_mode)
                or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError(f'Symlink/junction metadata destination is not supported: {path.name}')
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _atomic(path, data):
    fd, name = tempfile.mkstemp(prefix='.ludo-export-', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def _text(value):
    if not isinstance(value, str) or any(
        not (c in '\t\n\r' or '\x20' <= c <= '\ud7ff'
             or '\ue000' <= c <= '\ufffd' or '\U00010000' <= c <= '\U0010ffff')
        for c in value
    ):
        raise ValueError('Metadata must contain valid XML text')
    return value


def relative_path(value, *, windows=False):
    """Frontend-relative paths, including Windows separators; never drive/UNC paths."""
    value = _text(value).replace('\\', '/')
    if (not value or PureWindowsPath(value).drive or value.startswith('/')
            or any(part == '..' for part in value.split('/'))):
        raise ValueError('Frontend paths must be relative, without parent traversal')
    parts = [part for part in value.split('/') if part not in ('', '.')]
    if not parts or any(':' in p or p.endswith((' ', '.')) for p in parts):
        raise ValueError('Invalid frontend path')
    if windows and any(
        re.search(r'[<>:"|?*\x00-\x1f]', part)
        or re.match(r'(?i)^(CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|COM[1-9\u00b9\u00b2\u00b3]|'
                    r'LPT[1-9\u00b9\u00b2\u00b3])(?: *\.|$)', part)
        for part in parts
    ):
        raise ValueError('Invalid Windows frontend path')
    return './' + '/'.join(parts)


class _DocumentBuilder(ET.TreeBuilder):
    def __init__(self):
        super().__init__(insert_comments=True, insert_pis=True)
        self.depth = 0
        self.seen_root = False
        self.before = []
        self.after = []

    def start(self, tag, attrs):
        self.depth += 1
        self.seen_root = True
        return super().start(tag, attrs)

    def end(self, tag):
        element = super().end(tag)
        self.depth -= 1
        return element

    def comment(self, text):
        if self.depth:
            return super().comment(text)
        (self.after if self.seen_root else self.before).append(ET.Comment(text))

    def pi(self, target, text):
        if self.depth:
            return super().pi(target, text)
        (self.after if self.seen_root else self.before).append(ET.ProcessingInstruction(target, text))


class MetadataExporter:
    """A target is one existing platform directory, independent of either shell.

    Each source is an opaque, stable RomM instance ID (not a URL or credential).
    Input is the complete desired set for that source/target, not a partial page.
    The versioned sidecar is the authoritative ownership ledger. ludoId is a
    fallback for user path renames, not a frontend scraper's own ID.
    """
    def __init__(self, gamelist, *, case_sensitive=None):
        if case_sensitive is None:
            case_sensitive = os.name != 'nt'
        if type(case_sensitive) is not bool:
            raise ValueError('case_sensitive must be a boolean')
        self.path = Path(gamelist)
        if not self.path.is_absolute() or not self.path.parent.is_dir():
            raise ValueError('An absolute gamelist in an existing target directory is required')
        if self.path.name != 'gamelist.xml':
            raise ValueError('Metadata target must be gamelist.xml')
        self.root = self.path.parent.resolve()
        self.path = self.root / self.path.name
        self.ledger = self.root / '.ludo-metadata.json'
        self.journal = self.root / '.ludo-metadata-transaction.json'
        self.case_sensitive = case_sensitive

    def _relative(self, path):
        return relative_path(path, windows=os.name == 'nt' or not self.case_sensitive)

    def _key(self, path):
        path = path.replace('\\', '/')
        if not path.startswith('/') and not PureWindowsPath(path).drive:
            path = self.root.as_posix() + '/' + path
        if path.lower().startswith('//?/unc/'):
            path = '//' + path[8:]
        elif path.startswith('//?/'):
            path = path[4:]
        path = posixpath.normpath(path)
        return path if self.case_sensitive else path.casefold()

    @contextmanager
    def _locked(self):
        lock = ProcessLock(self.root / '.ludo-metadata.lock')
        if not lock.acquire():
            raise ExportConflict('Another metadata export owns this target')
        try:
            yield
        finally:
            lock.release()

    @staticmethod
    def _closed(frontend_closed):
        if frontend_closed is not True:
            raise ExportConflict('Close the frontend before applying or recovering metadata')

    def _load_ledger(self, data):
        ledger = json.loads(data) if data is not None else {'schema': SCHEMA, 'entries': {}}
        if (not isinstance(ledger, dict) or ledger.get('schema') != SCHEMA
                or not isinstance(ledger.get('entries'), dict)):
            raise ValueError('Unsupported metadata ledger; restore its backup before exporting')
        for identity, entry in ledger['entries'].items():
            if (not isinstance(identity, str) or not isinstance(entry, dict)
                    or not isinstance(entry.get('fields'), dict)
                    or set(entry['fields']) - (FIELDS | {'path', 'ludoId'})
                    or entry['fields'].get('ludoId') != identity
                    or 'path' not in entry['fields']):
                raise ValueError('Invalid metadata ledger entry')
            for field, value in entry['fields'].items():
                _text(value)
                if field == 'path' or field in MEDIA:
                    self._relative(value)
        return ledger

    def _plan(self, source, games):
        if _read(self.journal) is not None:
            raise ExportConflict('Interrupted export: recover before previewing')
        if not isinstance(source, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', source):
            raise ValueError('A stable opaque RomM source ID is required')
        if not isinstance(games, list):
            raise ValueError('games must be a complete list for this source and target')
        before = [_read(self.path), _read(self.ledger)]
        ledger = self._load_ledger(before[1])
        document = _DocumentBuilder()
        parser = ET.XMLParser(target=document)
        root = (ET.fromstring(before[0], parser=parser)
                if before[0] is not None else ET.Element('gameList'))
        if root.tag != 'gameList':
            raise ValueError('Expected a gameList XML root')
        paths, markers = {}, {}
        for game in root.findall('game'):
            for field in FIELDS | {'path', 'ludoId'}:
                if len(game.findall(field)) > 1:
                    raise ExportConflict(f'Duplicate frontend field: {field}')
            path = game.findtext('path')
            if not path:
                raise ExportConflict('Frontend game has no path')
            key = self._key(path)
            if key in paths:
                raise ExportConflict('Duplicate frontend paths; resolve them before export')
            paths[key] = game
            marker = game.findtext('ludoId')
            if marker:
                if marker in markers:
                    raise ExportConflict('Duplicate RomM identity in frontend')
                markers[marker] = game

        desired, media_hashes, warnings = {}, {}, []
        wanted_paths = set()
        for row in games:
            if (not isinstance(row, dict) or type(row.get('rom_id')) is not int
                    or row['rom_id'] <= 0 or not isinstance(row.get('fields'), dict)
                    or set(row['fields']) - FIELDS):
                raise ValueError('Each game needs a positive RomM ID, path and supported fields')
            identity = f'{source}:{row["rom_id"]}'
            fields = {k: _text(v) for k, v in row['fields'].items()}
            fields.update(path=self._relative(row.get('path')), ludoId=identity)
            if identity in desired or self._key(fields['path']) in wanted_paths:
                raise ValueError('Duplicate desired RomM identity or path')
            wanted_paths.add(self._key(fields['path']))
            for field in MEDIA & fields.keys():
                fields[field] = self._relative(fields[field])
                local = (self.root / fields[field][2:]).resolve()
                if not local.is_relative_to(self.root):
                    raise ValueError('Media must remain inside the target directory')
                if (local.suffix.lower() in ('.part', '.partial', '.tmp')
                        or not local.is_file() or local.stat().st_size == 0):
                    warnings.append({'rom_id': row['rom_id'], 'field': field,
                                     'reason': 'missing-or-incomplete-media'})
                    # Omission would remove a previous good image. Keep its
                    # ownership and reference until a complete replacement exists.
                    previous = ledger['entries'].get(identity, {}).get('fields', {})
                    if field in previous:
                        fields[field] = previous[field]
                    else:
                        del fields[field]
                else:
                    media_hashes[fields[field]] = _hash(local.read_bytes())
            desired[identity] = fields

        changes, conflicts, stale_media = [], [], set()
        entries = ledger['entries']
        for identity in sorted(set(desired) | {i for i in entries if i.startswith(source + ':')}):
            old = entries.get(identity)
            fields = desired.get(identity)
            game = markers.get(identity)
            if game is None and old:
                game = paths.get(self._key(old['fields']['path']))
                if game is not None and game.findtext('ludoId') not in (None, '', identity):
                    game = None
            if old and game is None:
                conflicts.append({'identity': identity, 'field': 'path', 'reason': 'user-removed-or-renamed'})
                continue
            if fields is None:
                if (game.attrib or (game.text or '').strip() or (game.tail or '').strip()
                        or any(child.tag not in old['fields'] or child.attrib
                                       or len(child) or (child.tail or '').strip()
                                       or (child.text or '') != old['fields'][child.tag]
                                       for child in game)
                        or any(game.findtext(k) != v for k, v in old['fields'].items())):
                    conflicts.append({'identity': identity, 'field': '*', 'reason': 'user-edited-removal'})
                    continue
                root.remove(game)
                paths.pop(self._key(game.findtext('path')))
                stale_media.update(v for k, v in old['fields'].items() if k in MEDIA)
                del entries[identity]
                changes.append({'identity': identity, 'action': 'remove'})
                continue
            collision = paths.get(self._key(fields['path']))
            if collision is not None and collision is not game:
                conflicts.append({'identity': identity, 'field': 'path', 'reason': 'path-collision'})
                continue
            if old is None:
                if game is not None:
                    conflicts.append({'identity': identity, 'field': '*', 'reason': 'unowned-identity'})
                    continue
                game = ET.SubElement(root, 'game')
                entries[identity] = {'fields': {}}
                old = entries[identity]
                changes.append({'identity': identity, 'action': 'add'})
            previous = old['fields']
            for field in sorted(set(previous) | set(fields)):
                element = game.find(field)
                current = (element.text or '') if element is not None else None
                if ((field in previous and current != previous[field])
                        or (field not in previous and element is not None)
                        or (element is not None and (
                            element.attrib or len(element) or (element.tail or '').strip()))):
                    conflicts.append({'identity': identity, 'field': field, 'reason': 'user-edited-field'})
                    continue
                wanted = fields.get(field)
                if current != wanted:
                    if field in MEDIA and current:
                        stale_media.add(current)
                    if field == 'path' and current:
                        paths.pop(self._key(current), None)
                    if wanted is None:
                        game.remove(element)
                    else:
                        if element is None:
                            element = ET.SubElement(game, field)
                        element.text = wanted
                    changes.append({'identity': identity, 'action': 'field', 'field': field})
                if wanted is None:
                    previous.pop(field, None)
                else:
                    previous[field] = wanted
            paths[self._key(game.findtext('path'))] = game

        # Never delete media: another frontend entry or a user can still own it.
        used_media = {self._key(g.findtext(k)) for g in root.findall('game') for k in MEDIA
                      if g.findtext(k)}
        stale_media = {p for p in stale_media if self._key(p) not in used_media}
        # XML parsers normalize literal CRs, so preserve field text with references.
        after_xml = (b"<?xml version='1.0' encoding='utf-8'?>\n" + b''.join(
            ET.tostring(node, encoding='utf-8').replace(b'\r', b'&#13;')
            for node in [*document.before, root, *document.after])
            if changes else before[0])
        after_ledger = _json(ledger)
        if before[1] is None and not entries:
            after_ledger = None
        elif before[1] is not None and json.loads(before[1]) == ledger:
            after_ledger = before[1]
        after = [after_xml, after_ledger]
        token = _hash(_json({'before': list(map(_hash, before)), 'after': list(map(_hash, after)),
                             'media': media_hashes, 'source': source, 'games': games,
                             'case_sensitive': self.case_sensitive}))
        return before, after, {'token': token, 'changes': changes, 'conflicts': conflicts,
                               'warnings': warnings, 'stale_media': sorted(stale_media),
                               'changed': before != after}

    def preview(self, source, games):
        with self._locked():
            return self._plan(source, games)[2]

    def apply(self, source, games, token, *, frontend_closed=False):
        self._closed(frontend_closed)
        with self._locked():
            before, after, report = self._plan(source, games)
            if token != report['token']:
                raise ExportConflict('Frontend, ledger, media or input changed; preview again')
            if not report['changed']:
                return {**report, 'backup': None}
            backup_root = self.root / '.ludo-metadata-backups'
            if backup_root.is_symlink():
                raise ValueError('Symlink backup directory is not supported')
            backup = backup_root / uuid.uuid4().hex
            backup.mkdir(parents=True)
            transaction = {'schema': SCHEMA, 'files': []}
            for path, old, new in zip((self.path, self.ledger), before, after):
                if old is not None:
                    _atomic(backup / path.name, old)
                transaction['files'].append({'name': path.name, 'before': _hash(old),
                                             'after': _hash(new),
                                             'data': base64.b64encode(old).decode('ascii')
                                             if old is not None else None})
            _atomic(backup / 'transaction.json', _json(transaction))
            # Journal first: a killed process is recoverable before any live write.
            _atomic(self.journal, _json(transaction))
            try:
                for path, old, new in zip((self.path, self.ledger), before, after):
                    if _read(path) != old:
                        raise ExportConflict('Concurrent frontend write detected; re-preview')
                    if new != old:
                        _atomic(path, new)
                if [_read(self.path), _read(self.ledger)] != after:
                    raise ExportConflict('Concurrent frontend write detected; backup retained')
                self.journal.unlink()
            except (OSError, ExportConflict):
                self._recover()
                raise
            return {**report, 'backup': str(backup)}

    def _recover(self):
        data = _read(self.journal)
        if data is None:
            return {'recovered': False}
        transaction = json.loads(data)
        if (not isinstance(transaction, dict) or transaction.get('schema') != SCHEMA
                or not isinstance(transaction.get('files'), list)
                or not all(isinstance(f, dict) for f in transaction['files'])
                or [f.get('name') for f in transaction['files']]
                != [self.path.name, self.ledger.name]):
            raise ValueError('Invalid recovery journal; restore the backup manually')
        restores = []
        for item in transaction['files']:
            if (not {'before', 'after', 'data'} <= item.keys()
                    or any(value is not None and (
                        not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value))
                        for value in (item['before'], item['after']))
                    or (item['data'] is not None and not isinstance(item['data'], str))):
                raise ValueError('Invalid recovery journal; restore the backup manually')
            old = base64.b64decode(item['data'], validate=True) if item['data'] is not None else None
            if _hash(old) != item['before']:
                raise ValueError('Corrupt recovery journal')
            path = self.root / item['name']
            current = _hash(_read(path))
            if current not in (item['before'], item['after']):
                raise ExportConflict('Concurrent edit retained; reconcile the backup before recovery')
            if current != item['before']:
                restores.append((path, old, current))
        for path, old, current in restores:
            if _hash(_read(path)) != current:
                raise ExportConflict('Concurrent edit during recovery; backup retained')
            if old is None:
                path.unlink()
            else:
                _atomic(path, old)
        if any(_hash(_read(self.root / item['name'])) != item['before']
               for item in transaction['files']):
            raise ExportConflict('Concurrent edit during recovery; backup retained')
        self.journal.unlink()
        return {'recovered': True}

    def recover(self, *, frontend_closed=False):
        self._closed(frontend_closed)
        with self._locked():
            return self._recover()
