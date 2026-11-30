"""ES-DE 3.1.1 roots and metadata adapter, independent of the hosting shell.

ES-DE media is filename-based, not legacy EmulationStation image XML. This
adapter never executes es_systems commands or changes emulator save ownership.
"""
import hashlib
import json
import ntpath
import os
import posixpath
import re
import stat
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PureWindowsPath

from . import paths
from .process_lock import ProcessLock


class EsDeError(ValueError):
    pass


METADATA_FIELDS = frozenset({
    'name', 'desc', 'rating', 'releasedate', 'developer', 'publisher',
    'genre', 'players',
})
MEDIA_TYPES = frozenset({
    'covers', 'screenshots', 'titlescreens', 'miximages', '3dboxes',
    'backcovers', 'fanart', 'marquees', 'physicalmedia', 'videos', 'manuals',
})


def expand_path(value, home, binary, rom=None, cwd=None):
    """Expand only ES-DE variables, never shell/environment substitutions.

    PureWindowsPath inputs allow drive/UNC rules to be tested on other hosts.
    Unqualified relative settings require the frontend's explicit working dir.
    """
    windows = isinstance(home, PureWindowsPath)
    cls = type(home)
    text = value.replace('\\', '/') if windows else value
    if text == '~' or text.startswith('~/'):
        text = str(home) + text[1:]
    for variable, root in (('%ESPATH%', binary), ('%ROMPATH%', rom)):
        if variable in text:
            if root is None:
                raise EsDeError(f'{variable} is not valid here')
            text = text.replace(variable, str(root))
    if re.search(r'%[^%]+%', text) or text.startswith('~'):
        raise EsDeError(f'Unsupported ES-DE path: {value}')
    path = cls(text)
    if windows and path.anchor and not path.is_absolute():
        raise EsDeError(f'Drive-relative or rooted Windows path is ambiguous: {value}')
    if not path.is_absolute():
        if cwd is None:
            raise EsDeError(f'Relative ES-DE setting requires its launch working directory: {value}')
        path = cwd / path
    normalize = ntpath.normpath if windows else posixpath.normpath
    return cls(normalize(str(path)))


def _component(value):
    if not isinstance(value, str):
        raise EsDeError(f'Invalid ES-DE system name: {value!r}')
    try:
        paths._validate_directory_name(value)
    except ValueError as error:
        raise EsDeError(f'Invalid ES-DE system name: {value!r}') from error
    return value


def _xml(path, root_name, fragments=False):
    return _parse_xml(path.read_bytes(), path, root_name, fragments)


def _parse_xml(data, path, root_name, fragments=False):
    text = data.decode('utf-8-sig')
    if '<!DOCTYPE' in text or '<!ENTITY' in text:
        raise EsDeError(f'DTDs are not supported: {path}')
    if fragments:
        text = re.sub(r'<\?xml.*?\?>', '', text, count=1, flags=re.S)
        text = f'<{root_name}>' + text + f'</{root_name}>'
    try:
        root = ET.fromstring(text, parser=ET.XMLParser(
            target=ET.TreeBuilder(insert_comments=True, insert_pis=True)))
    except ET.ParseError as error:
        raise EsDeError(f'Invalid ES-DE XML in {path}: {error}') from error
    if root.tag != root_name:
        raise EsDeError(f'Expected {root_name} in {path}')
    return root


@dataclass(frozen=True)
class Installation:
    executable: Path
    home: Path
    data: Path
    roms: Path
    media: Path
    bundled_systems: Path
    cwd: Path | None = None

    def systems_paths(self):
        custom = self.data / 'custom_systems' / 'es_systems.xml'
        if custom.is_file():
            yield custom
            if _xml(custom, 'document', fragments=True).find('loadExclusive') is not None:
                return
        if not self.bundled_systems.is_file():
            raise EsDeError(f'ES-DE bundled systems are missing: {self.bundled_systems}')
        yield self.bundled_systems

    def systems(self):
        systems = {}
        names_by_path = {}
        for path in self.systems_paths():
            seen = set()
            root = _xml(path, 'document', fragments=True).find('systemList')
            if root is None:
                raise EsDeError(f'Expected systemList in {path}')
            for element in root.findall('system'):
                name = _component((element.findtext('name') or '').strip())
                key = self.path_key(name)
                if key in names_by_path and names_by_path[key] != name:
                    raise EsDeError(f'ES-DE systems share a case-insensitive data path: {name}')
                names_by_path[key] = name
                if name in seen:
                    continue  # ES-DE uses the first definition within each file.
                if (any(not (element.findtext(tag) or '').strip()
                        for tag in ('fullname', 'path', 'extension'))
                        or not element.findall('command')):
                    raise EsDeError(f'Incomplete ES-DE system {name} in {path}')
                seen.add(name)
                systems.setdefault(name, element)
        return systems

    def system_root(self, system):
        _component(system)
        element = self.systems().get(system)
        if element is None:
            raise EsDeError(f'Unknown ES-DE system: {system}')
        value = (element.findtext('path') or '').strip()
        if not value:
            raise EsDeError(f'ES-DE system has no ROM path: {system}')
        return expand_path(value, self.home, self.executable.parent, self.roms, self.cwd)

    def game_path(self, system, game):
        root = self.system_root(system).resolve()
        game = Path(game)
        if not game.is_absolute():
            raise EsDeError(f'An absolute local ROM path is required: {game}')
        game = game.resolve()
        try:
            relative = game.relative_to(root)
        except ValueError as error:
            raise EsDeError(f'Game is outside the {system} ROM root: {game}') from error
        if not relative.parts or not game.is_file():
            raise EsDeError(f'Export requires a completed local ROM file: {game}')
        return './' + relative.as_posix()

    def media_path(self, system, game, kind, extension):
        extensions = (('.pdf',) if kind == 'manuals' else
                      ('.mp4', '.mkv', '.avi', '.wmv', '.mov') if kind == 'videos'
                      else ('.png', '.jpg'))
        if kind not in MEDIA_TYPES or extension not in extensions:
            raise EsDeError('Unsupported ES-DE media type or extension')
        relative = Path(self.game_path(system, game)[2:])
        return self.media / system / kind / relative.with_suffix(extension)

    def gamelist(self, system):
        return self.data / 'gamelists' / _component(system) / 'gamelist.xml'

    def gamelist_key(self, system, value):
        """Compare valid absolute/relative entries without rewriting user paths."""
        if not value:
            raise EsDeError('ES-DE game entry has no path')
        root = self.system_root(system).resolve()
        path = Path(value)
        if isinstance(path, PureWindowsPath) and path.anchor and not path.is_absolute():
            raise EsDeError(f'Ambiguous Windows gamelist path: {value}')
        if path.is_absolute():
            resolved = path.resolve()
        elif value.startswith(('./', '.\\')):
            resolved = (root / path).resolve()
        elif self.cwd is not None:
            resolved = (self.cwd / path).resolve()
        else:
            raise EsDeError(f'Relative gamelist path requires its launch working directory: {value}')
        if resolved.is_relative_to(root):
            return './' + resolved.relative_to(root).as_posix()
        return value

    def path_key(self, value):
        return ntpath.normcase(value) if isinstance(self.home, PureWindowsPath) else value

    def system_for_game(self, game):
        game = Path(game).resolve()
        matches = []
        for name in self.systems():
            root = self.system_root(name).resolve()
            if game.is_relative_to(root):
                matches.append((len(root.parts), name))
        matches.sort(reverse=True)
        if not matches or (len(matches) > 1 and matches[0][0] == matches[1][0]):
            raise EsDeError('ROM does not belong to a unique configured ES-DE system')
        return matches[0][1]

    def core_for_game(self, system, game, available):
        """Resolve supported RetroArch commands only; never interpret shell XML."""
        element = self.systems()[system]
        label = None
        gamelist = self.gamelist(system)
        if gamelist.is_file():
            root = _xml(gamelist, 'gameList')
            label = root.findtext('alternativeEmulator/label')
            path = self.path_key(self.game_path(system, game))
            for entry in root.findall('game'):
                if self.path_key(self.gamelist_key(system, entry.findtext('path'))) == path:
                    label = entry.findtext('altemulator') or label
                    break
        commands = element.findall('command')
        if label:
            commands = [command for command in commands if command.get('label') == label]
        if len(commands) != 1 and label:
            raise EsDeError('ES-DE alternative emulator label is missing or ambiguous')
        text = (commands[0].text or '').strip() if commands else ''
        match = re.fullmatch(
            r'%EMULATOR_RETROARCH%\s+-L\s+("?)%CORE_RETROARCH%[/\\]'
            r'([^\s/"\\]+)_libretro\.(?:dll|so|dylib)\1\s+%ROM%', text)
        if match and match[2] in available:
            return match[2]
        raise EsDeError('ES-DE selected command is not a supported available RetroArch core')


def _default_home(platform, cwd=None):
    if platform == 'windows':
        drive, directory = os.environ.get('HOMEDRIVE'), os.environ.get('HOMEPATH')
        return drive + directory if drive and directory else str(cwd or os.getcwd())
    return os.environ.get('HOME') or str(cwd or os.getcwd())


def resolve(executable, *, home=None, home_override=None, cwd=None, platform=None):
    platform = platform or ('windows' if os.name == 'nt' else 'linux')
    for name, value in (('executable', executable), ('home', home_override or home), ('cwd', cwd)):
        if value and not Path(value).is_absolute():
            raise EsDeError(f'ES-DE {name} requires an absolute path: {value}')
    executable = Path(executable).resolve()
    if not executable.is_file():
        raise EsDeError(f'ES-DE executable is missing: {executable}')
    binary = executable.parent
    home = Path(home or _default_home(platform, cwd)).resolve()
    marker = binary / 'portable.txt'
    if home_override:
        home = Path(home_override).resolve()
    elif marker.is_file():
        lines = marker.read_text(encoding='utf-8-sig').splitlines()
        relative = lines[0] if lines else ''
        if PureWindowsPath(relative).anchor or Path(relative).is_absolute():
            raise EsDeError('portable.txt must contain a path relative to the executable')
        home = (binary / relative.replace('\\', '/')).resolve()
    if not home.is_dir():
        raise EsDeError(f'ES-DE home is missing: {home}')
    data = home / 'ES-DE'
    if platform != 'windows' and os.environ.get('ESDE_APPDATA_DIR'):
        data = expand_path(os.environ['ESDE_APPDATA_DIR'], home, binary,
                           cwd=Path(cwd).resolve() if cwd else None)
    elif not data.exists() and (home / '.emulationstation').exists():
        raise EsDeError('Legacy .emulationstation data requires frontend migration before integration')
    settings = data / 'settings' / 'es_settings.xml'
    values = {}
    if settings.is_file():
        values = {e.get('name'): e.get('value', '')
                  for e in _xml(settings, 'settings', fragments=True).iter('string')}
    elif (data / 'es_settings.xml').exists():
        raise EsDeError('Legacy ES-DE settings require the frontend migration before integration')
    cwd = Path(cwd).resolve() if cwd else None
    roms = expand_path(values.get('ROMDirectory') or str(home / 'ROMs'), home, binary, cwd=cwd)
    media = expand_path(values.get('MediaDirectory') or str(data / 'downloaded_media'),
                        home, binary, cwd=cwd)
    bundled = binary / 'resources' / 'systems' / platform / 'es_systems.xml'
    return Installation(executable, home, data, roms, media, bundled, cwd)


def from_settings(settings):
    executable = settings.get('ES-DE', 'executable', '')
    if not executable:
        return None
    return resolve(executable, home_override=settings.get('ES-DE', 'home', '') or None,
                   cwd=settings.get('ES-DE', 'working_directory', '') or None)


def _read(path):
    _destination(path)
    try:
        data = path.read_bytes()
        if not data:
            raise EsDeError(f'Empty ES-DE metadata file requires manual resolution: {path}')
        return data
    except FileNotFoundError:
        return b''


def _destination(path):
    for component in (path, *path.parents):
        try:
            info = component.lstat()
        except FileNotFoundError:
            continue
        if (stat.S_ISLNK(info.st_mode)
                or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise EsDeError(f'Symlink/junction metadata destinations are not supported: {path}')


def _sync_directory(directory):
    if os.name != 'nt':
        fd = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _unlink(path):
    _destination(path)
    path.unlink(missing_ok=True)
    _sync_directory(path.parent)


def _atomic(path, data):
    _destination(path)
    fd, tmp = tempfile.mkstemp(prefix='.ludo-esde-', dir=path.parent)
    try:
        try:
            stream = os.fdopen(fd, 'wb')
        except BaseException:
            os.close(fd)
            raise
        with stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
        _sync_directory(path.parent)
    finally:
        Path(tmp).unlink(missing_ok=True)


@dataclass(frozen=True)
class ExportPlan:
    target: Path
    rom_root: Path
    before: tuple[bytes, bytes]
    after: tuple[bytes, bytes]
    conflicts: tuple[str, ...]

    @property
    def token(self):
        return hashlib.sha256(json.dumps(
            [str(self.target.resolve()), str(self.rom_root.resolve()),
             *[part.hex() for part in self.before + self.after]]
        ).encode()).hexdigest()

    @property
    def changed(self):
        return self.before != self.after


def preview(installation, system, source, games):
    """Conservative incremental export; existing user fields are never adopted.

    source is the stable RomM server identity supplied by the managed-export
    caller. Deletions, renames and media downloads belong to that caller.
    """
    if not isinstance(source, str) or not source:
        raise EsDeError('A stable metadata source identity is required')
    target = installation.gamelist(system)
    if target.with_name('.ludo-esde-pending.json').exists():
        raise EsDeError('Interrupted ES-DE export requires rollback before preview')
    ledger_path = target.with_name('.ludo-esde.json')
    before = (_read(target), _read(ledger_path))
    root = _parse_xml(before[0], target, 'gameList') if before[0] else ET.Element('gameList')
    original_xml = ET.tostring(root)
    ledger = _ledger(before[1]) if before[1] else {'version': 1, 'source': source, 'games': {}}
    if ledger.get('version') != 1 or ledger.get('source') != source:
        raise EsDeError('ES-DE metadata ledger belongs to another source or schema')
    entries = {}
    for entry in root.findall('game'):
        if any(len(entry.findall(field)) > 1 for field in METADATA_FIELDS | {'path'}):
            raise EsDeError('Duplicate ES-DE metadata fields require manual resolution')
        path = installation.path_key(installation.gamelist_key(system, entry.findtext('path')))
        if path in entries:
            raise EsDeError(f'Duplicate ES-DE game path: {path}')
        entries[path] = entry
    conflicts, seen = [], set()
    for game in games:
        identity = str(game['id'])
        if identity in seen:
            raise EsDeError(f'Duplicate RomM identity: {identity}')
        seen.add(identity)
        path = installation.game_path(system, game['path'])
        key = installation.path_key(path)
        metadata = game['metadata']
        if not isinstance(metadata, dict) or set(metadata) - METADATA_FIELDS:
            raise EsDeError('Only documented descriptive ES-DE metadata fields may be exported')
        if any(not isinstance(value, str) or re.search(
                r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]', value)
               for value in metadata.values()):
            raise EsDeError('ES-DE metadata must be valid XML strings')
        metadata = {field: value.replace('\r\n', '\n').replace('\r', '\n')
                    for field, value in metadata.items()}
        if 'rating' in metadata and not 0 <= float(metadata['rating']) <= 1:
            raise EsDeError('ES-DE rating must be between 0 and 1')
        if metadata.get('releasedate'):
            if not re.fullmatch(r'\d{8}T\d{6}', metadata['releasedate']):
                raise EsDeError('ES-DE release dates require YYYYMMDDTHHMMSS')
            datetime.strptime(metadata['releasedate'], '%Y%m%dT%H%M%S')
        old = ledger['games'].get(identity, {'path': path, 'fields': {}})
        if installation.path_key(old['path']) != key:
            raise EsDeError(f'RomM game {identity} moved; resolve its rename before exporting')
        if any(other != identity and installation.path_key(item['path']) == key
               for other, item in ledger['games'].items()):
            raise EsDeError(f'ES-DE path already belongs to another RomM game: {path}')
        entry = entries.get(key)
        if entry is None:
            entry = ET.SubElement(root, 'game')
            ET.SubElement(entry, 'path').text = path
            entries[key] = entry
        for field, value in metadata.items():
            node = entry.find(field)
            current = (node.text or '') if node is not None else None
            owned = field in old['fields']
            if (owned and current != old['fields'][field]) or (not owned and node is not None):
                conflicts.append(f'{identity}:{field}')
                continue
            if node is None:
                node = ET.SubElement(entry, field)
            node.text = value
            old['fields'][field] = value
        ledger['games'][identity] = old
    after_xml = ET.tostring(root, encoding='utf-8', xml_declaration=True)
    # Avoid rewriting frontend formatting on an idempotent update.
    if before[0] and original_xml == ET.tostring(root):
        after_xml = before[0]
    after_ledger = json.dumps(ledger, ensure_ascii=False, sort_keys=True, indent=2).encode('utf-8')
    return ExportPlan(target, installation.system_root(system).resolve(),
                      before, (after_xml, after_ledger), tuple(conflicts))


def _targets(target):
    return target, target.with_name('.ludo-esde.json')


def _ledger(data):
    ledger = json.loads(data)
    if (not isinstance(ledger, dict) or ledger.get('version') != 1
            or not isinstance(ledger.get('source'), str)
            or not isinstance(ledger.get('games'), dict)):
        raise EsDeError('Invalid ES-DE ownership ledger')
    for game in ledger['games'].values():
        if (not isinstance(game, dict) or not isinstance(game.get('path'), str)
                or not isinstance(game.get('fields'), dict)
                or set(game['fields']) - METADATA_FIELDS
                or any(not isinstance(value, str) for value in game['fields'].values())):
            raise EsDeError('Invalid ES-DE ownership ledger game')
        game['fields'] = {field: value.replace('\r\n', '\n').replace('\r', '\n')
                          for field, value in game['fields'].items()}
    return ledger


def _snapshots(backup, backup_path):
    if not isinstance(backup, dict) or backup.get('version') != 1:
        raise EsDeError('Unsupported ES-DE backup version')
    snapshots = []
    for name in ('before', 'after'):
        parts = backup.get(name)
        if (not isinstance(parts, list) or len(parts) != 2
                or any(not isinstance(part, str) or not re.fullmatch(r'(?:[0-9a-f]{2})*', part)
                       for part in parts)):
            raise EsDeError('Invalid ES-DE backup snapshot')
        pair = tuple(bytes.fromhex(part) for part in parts)
        if pair[0]:
            _parse_xml(pair[0], backup_path, 'gameList')
        if pair[1]:
            _ledger(pair[1])
        snapshots.append(pair)
    return snapshots


def _rollback(target, backup_path):
    """Restore both snapshots under the export lock, refusing foreign edits."""
    target = Path(target)
    backup = json.loads(_read(backup_path))
    before, after = _snapshots(backup, backup_path)
    previous = None
    if 'previous_backup' in backup:
        value = backup['previous_backup']
        if not isinstance(value, str) or not re.fullmatch(r'(?:[0-9a-f]{2})*', value):
            raise EsDeError('Invalid ES-DE previous backup')
        previous = bytes.fromhex(value)
        if previous:
            _snapshots(json.loads(previous), backup_path)
    files = _targets(target)
    if any(_read(path) not in (old, new) for path, old, new in zip(files, before, after)):
        raise EsDeError('Cannot roll back ES-DE metadata after a frontend edit')
    for path, data in zip(files, before):
        if data:
            _atomic(path, data)
        else:
            _unlink(path)
    if previous is not None:
        previous_path = target.with_name('.ludo-esde-backup.json')
        if previous:
            _atomic(previous_path, previous)
        else:
            _unlink(previous_path)


def _closed(frontend_closed):
    if frontend_closed is not True:
        raise EsDeError('Close ES-DE before exporting; live gamelist reload is unsafe')
    import psutil
    try:
        for process in psutil.process_iter(['name']):
            if not process.info['name']:
                raise EsDeError('Cannot verify frontend closure: a process name is unavailable')
            if process.info['name'].lower() in (
                    'es-de', 'es-de.exe', 'emulationstation', 'emulationstation.exe'):
                raise EsDeError('ES-DE is running; close it before editing metadata')
    except psutil.Error as error:
        raise EsDeError(f'Cannot verify frontend closure: {error}') from error


def rollback(target, *, frontend_closed=False):
    _closed(frontend_closed)
    target = Path(target)
    _destination(target.with_name('.ludo-esde.lock'))
    lock = ProcessLock(target.with_name('.ludo-esde.lock'))
    if not lock.acquire():
        raise EsDeError('Another ES-DE export owns this gamelist')
    try:
        pending = target.with_name('.ludo-esde-pending.json')
        _rollback(target, pending if pending.exists() else target.with_name('.ludo-esde-backup.json'))
        _unlink(pending)
    finally:
        lock.release()


def commit(plan, token, *, frontend_closed=False):
    _closed(frontend_closed)
    if token != plan.token:
        raise EsDeError('ES-DE preview changed; review a fresh preview')
    _destination(plan.target.with_name('.ludo-esde.lock'))
    plan.target.parent.mkdir(parents=True, exist_ok=True)
    lock = ProcessLock(plan.target.with_name('.ludo-esde.lock'))
    if not lock.acquire():
        raise EsDeError('Another ES-DE export owns this gamelist')
    try:
        pending = plan.target.with_name('.ludo-esde-pending.json')
        if pending.exists():
            raise EsDeError('Interrupted ES-DE export requires rollback before writing')
        if tuple(_read(path) for path in _targets(plan.target)) != plan.before:
            raise EsDeError('ES-DE metadata changed after preview')
        if not plan.changed:
            return False
        backup = {'version': 1, 'before': [part.hex() for part in plan.before],
                  'after': [part.hex() for part in plan.after]}
        backup_data = json.dumps(backup).encode()
        backup_path = plan.target.with_name('.ludo-esde-backup.json')
        previous_backup = _read(backup_path)
        if previous_backup:
            _snapshots(json.loads(previous_backup), backup_path)
        journal_data = json.dumps({**backup, 'previous_backup': previous_backup.hex()}).encode()
        _atomic(pending, journal_data)
        try:
            _atomic(backup_path, backup_data)
            for path, data in zip(_targets(plan.target), plan.after):
                _atomic(path, data)
        except OSError:
            _rollback(plan.target, pending)
            _unlink(pending)
            raise
        _unlink(pending)
        return True
    finally:
        lock.release()
