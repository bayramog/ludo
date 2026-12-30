"""What changed in a platform's BIOS files on RomM since they were downloaded.

The BIOS folder is shared: the user, EmuDeck and the emulators put files there
too. So what came from RomM is written down, in bios_files.json:

    {server: {platform slug: {file name: {'path', 'md5', 'size', 'mtime'}}}}

``path`` is relative to the BIOS folder, ``md5`` is RomM's, ``size`` and
``mtime`` are those of the file here. One that was here already, the same as
RomM's, is written down too, as ``adopted``: it is the user's, so it is copied
before it is replaced, and never renamed or removed. Only one of the others, still as it was
downloaded, is ever taken for a file RomM no longer has: an emulator can be
looking for any other by its name. The exception is TAKES_EVERY_FILE.

``server`` below is {slug: {'name', 'files': [{'file_name', 'size', 'md5'}]}}.
"""
import hashlib
import json
import logging
import os
import shutil
import threading
from dataclasses import dataclass
from pathlib import Path

from . import paths

log = logging.getLogger(__name__)

ADDED = 'added'         # RomM has it, this machine doesn't
CHANGED = 'changed'     # other content on RomM
RENAMED = 'renamed'     # the file ``old`` is the one RomM now calls ``name``
REMOVED = 'removed'     # RomM no longer has it

# The emulator writes in these: they hold the user's data and settings, so
# RomM's is only good for a first start.
_WRITTEN_BY_EMULATORS = {'xbox_hdd.qcow2', 'xbox_eeprom.bin', 'eeprom.bin'}

# {folder: suffix} of the cores that take every such file of their folder,
# whatever its name. There, one that RomM has under another name is in the way:
# Vita3K's took a font package for the system firmware, and no game started.
TAKES_EVERY_FILE = {'vita3k': '.pup'}

_lock = threading.RLock()       # the record's
_busy = {}                      # {platform slug: the lock of who changes its files}


@dataclass(frozen=True)
class Change:
    kind: str
    name: str
    size: int = 0
    old: str = ''
    path: Path | None = None    # the file here, but for an added one


def is_name(name):
    """Is it only that? RomM's names are joined to folders of this machine."""
    return bool(name) and name not in ('.', '..') and not set(name) & set('/\\:\0')


def server_files(platforms):
    """``server``, out of RomM's /api/platforms."""
    return {str(p.get('slug') or '').lower(): {
        'name': p.get('name') or p.get('slug') or '',
        'files': [{'file_name': f['file_name'], 'size': f.get('file_size_bytes') or 0,
                   'md5': (f.get('md5_hash') or '').lower()}
                  for f in p.get('firmware') or [] if f.get('file_name')],
    } for p in platforms if isinstance(p, dict)}


def _md5(path):
    digest = hashlib.md5()
    with open(path, 'rb') as f:
        while chunk := f.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


class _Record:
    """What came from one server."""

    def __init__(self, server_url):
        self._file = paths.machine_dir() / 'bios_files.json'
        self._server = str(server_url or '').rstrip('/').lower()

    def _read(self):
        try:
            data = json.loads(self._file.read_text(encoding='utf-8'))
        except (FileNotFoundError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _mine(self, data):
        mine = data.get(self._server)
        return mine if isinstance(mine, dict) else {}

    def slugs(self):
        return [slug for slug, files in self._mine(self._read()).items() if files]

    def of(self, slug):
        files = self._mine(self._read()).get(slug)
        return {name: e for name, e in files.items()
                if isinstance(e, dict) and isinstance(e.get('path'), str)
                } if isinstance(files, dict) else {}

    def update(self, slug, put=None, drop=()):
        with _lock:
            data = self._read()     # the desktop app and the plugin can both be open
            mine = data[self._server] = self._mine(data)
            files = {**self.of(slug), **(put or {})}
            mine[slug] = {n: e for n, e in files.items() if n not in drop}
            # Two platforms can want different files of the same name: the one
            # that lost its own is to see it.
            now = {e['path']: e['md5'] for e in (put or {}).values()}
            for other in mine:
                if other != slug and isinstance(mine[other], dict):
                    mine[other] = {n: e for n, e in mine[other].items()
                                   if now.get(e.get('path'), e.get('md5')) == e.get('md5')}
            part = self._file.with_name(f'.{self._file.name}.{os.getpid()}')
            part.write_text(json.dumps(data, indent=1), encoding='utf-8')
            os.replace(part, self._file)


class BiosSync:
    """One server's BIOS files against those of the BIOS folder."""

    def __init__(self, manager, server_url):
        self._manager = manager
        self._root = Path(manager.system_dir)
        self._record = _Record(server_url)

    # ── looking ─────────────────────────────────────────────────────────────

    def known_slugs(self):
        """The platforms with files from RomM that are still here."""
        return [slug for slug in self._record.slugs()
                if any((self._root / e['path']).is_file() for e in self._record.of(slug).values())]

    def changes(self, server, slug, quick=False):
        """The Changes for a platform. ``quick`` reads no file: it knows only of
        those written down, and can take a file replaced by hand for a changed
        one."""
        if not is_name(slug):
            return []
        entry = server.get(slug) or {}
        files = [f for f in entry.get('files') or [] if is_name(f['file_name'])]
        folder = self._folder(entry.get('name') or slug)
        known = self._record.of(slug)
        index = None if quick else self._index()
        found, missing, same = [], [], {}
        for f in files:
            name = f['file_name']
            here = self._find(name, known.get(name), folder)
            others = (index or {}).get(name.lower(), [])
            recased = None if here else self._recased(name, known)
            if recased:
                found.append(Change(RENAMED, name, f['size'], recased.name, recased))
                continue
            if not here and not others:
                if not quick:
                    missing.append(f)
                continue
            path = next((p for p in dict.fromkeys([*here, *others])
                         if self._is_same(f, p, known.get(name), quick)), None)
            if path:
                entry = known.get(name)
                if (not quick and self._is_ours(path)
                        and (not entry or entry.get('md5') != f['md5']
                             or self._root / entry['path'] != path)):
                    same[name] = {**self._entry(path, f['md5']), 'adopted': True}
            # Elsewhere, one of the same name can be another file: Dolphin has
            # an IPL.bin per region.
            elif (here and name.lower() not in _WRITTEN_BY_EMULATORS
                    and self._is_ours(here[0])):
                found.append(Change(CHANGED, name, f['size'], path=here[0]))
        if same:
            self._record.update(slug, same)
        missing = {f['file_name']: f for f in missing}
        for path, md5 in self._gone(server, slug, files, folder, known, quick):
            new = next((f for f in missing.values() if md5 and f['md5'] == md5), None)
            if new:
                del missing[new['file_name']]
                found.append(Change(RENAMED, new['file_name'], new['size'], path.name, path))
            else:
                found.append(Change(REMOVED, path.name, path.stat().st_size, path=path))
        return [*(Change(ADDED, f['file_name'], f['size']) for f in missing.values()), *found]

    def _gone(self, server, slug, files, folder, known, quick):
        """[(path, md5)] of what RomM had, or has under another name."""
        # A file two platforms share stays as long as one of them has it.
        listed = {f['file_name'].lower() for p in server.values() for f in p['files']}
        gone = {}
        for name, e in known.items():
            path = self._root / e['path']
            if (not e.get('adopted')
                    and name.lower() not in listed and name.lower() not in _WRITTEN_BY_EMULATORS
                    and path.is_file() and self._is_ours(path) and self._untouched(path, e)):
                gone[path] = e.get('md5') or ''
        suffix = TAKES_EVERY_FILE.get(folder.name)
        if suffix and not quick and folder.is_dir():
            by_size = {}
            for f in files:
                if f['md5']:
                    by_size.setdefault(f['size'], set()).add(f['md5'])
            for path in sorted(folder.iterdir()):
                if (path in gone or path.name.lower() in listed or path.name.startswith('.')
                        or path.suffix.lower() != suffix
                        or not path.is_file() or not self._is_ours(path)):
                    continue
                same_size = by_size.get(path.stat().st_size)
                md5 = _md5(path) if same_size else ''
                if md5 and md5 in same_size:
                    gone[path] = md5
        return list(gone.items())

    def _recased(self, name, known):
        """A file from RomM whose name now has other capitals there."""
        for old, entry in known.items():
            path = self._root / entry['path']
            if (not entry.get('adopted') and old != name and old.lower() == name.lower() and path.name == old
                    and path.is_file() and self._is_ours(path)):
                return path
        return None

    def _folder(self, platform_name):
        return self._manager.bios_folder(platform_name)

    def _index(self):
        """{file name in lower case: [paths]}"""
        index = {}
        for folder, _, names in os.walk(self._root):
            for name in names:
                index.setdefault(name.lower(), []).append(Path(folder) / name)
        return index

    def _find(self, name, entry, folder):
        """The file where it was written down to be, or where it would go."""
        places = [self._root / entry['path']] if entry else []
        return [p for p in (*places, folder / name, self._root / name) if p.is_file()]

    def _is_same(self, f, path, entry, quick):
        if f['size'] and not path.stat().st_size:
            return False        # all a power cut left of it
        if entry and f['md5'] and entry.get('md5') == f['md5'] \
                and path == self._root / entry['path']:
            return True         # an emulator may have written in it since
        if quick:
            return not (entry and f['md5'])
        if f['size'] and path.stat().st_size != f['size']:
            return False
        return not f['md5'] or _md5(path) == f['md5']

    def _is_ours(self, path):
        """A link, or a folder that is one, leads to someone else's files."""
        return (not path.is_symlink()
                and path.parent.resolve().is_relative_to(self._root.resolve()))

    @staticmethod
    def _untouched(path, entry):
        st = path.stat()
        if (st.st_size, st.st_mtime) == (entry.get('size'), entry.get('mtime')):
            return True
        return bool(entry.get('md5')) and st.st_size == entry.get('size') \
            and _md5(path) == entry['md5']

    def _entry(self, path, md5):
        st = path.stat()
        return {'path': path.relative_to(self._root).as_posix(), 'md5': md5,
                'size': st.st_size, 'mtime': st.st_mtime}

    # ── doing ───────────────────────────────────────────────────────────────

    def downloaded(self, slug, name, md5, path):
        """Write down a file that has just come from RomM."""
        self._record.update(slug, {name: self._entry(Path(path), (md5 or '').lower())})

    @staticmethod
    def _alone(slug):
        with _lock:
            return _busy.setdefault(slug, threading.RLock())

    def rename(self, server, slug, name):
        """Give its new name to the file RomM now calls ``name``, for a core
        that TAKES_EVERY_FILE. False when it is to be downloaded."""
        folder = self._folder((server.get(slug) or {}).get('name') or slug)
        if folder.name not in TAKES_EVERY_FILE:
            return False
        with self._alone(slug):
            change = next((c for c in self.changes(server, slug)
                           if (c.kind, c.name) == (RENAMED, name)), None)
            if change:
                self._rename(server, slug, change)
            return bool(change)

    def _rename(self, server, slug, change):
        target = change.path.with_name(change.name)
        if target.exists():     # the same name in another case, or just arrived
            if not target.samefile(change.path):
                raise FileExistsError(str(target))
        os.replace(change.path, target)
        md5 = next(f['md5'] for f in server[slug]['files'] if f['file_name'] == change.name)
        was = self._record.of(slug).get(change.old)
        if was and _md5(target) != md5:
            md5 = was['md5']    # changed there too: that is for the next look
        entry = self._entry(target, md5)
        if not was or was.get('adopted'):
            entry['adopted'] = True
        self._record.update(slug, {change.name: entry}, drop=(change.old,))
        log.info("[BIOS-SYNC] %s: %s is now %s", slug, change.old, change.name)

    def apply(self, server, slug, download, only=None):
        """Make the files here those of RomM. ``download(name, path)`` puts one
        at ``path`` (None: where the platform's go) and says if it could.
        ``only``: the (kind, old, name) the user agreed to, RomM may have moved
        since. Returns (what was done, the names that failed)."""
        with self._alone(slug):
            todo = [c for c in self.changes(server, slug)
                    if only is None or (c.kind, c.old, c.name) in only]
            done, failed = [], []
            # What RomM no longer has goes last, once its replacement is here.
            order = (RENAMED, ADDED, CHANGED, REMOVED)
            for change in sorted(todo, key=lambda c: order.index(c.kind)):
                if change.kind == REMOVED and failed:
                    break
                try:
                    if self._apply(server, slug, change, download):
                        done.append(change)
                        continue
                except OSError as e:
                    log.warning("[BIOS-SYNC] %s: %s %s: %s", slug, change.kind, change.name, e)
                failed.append(change.name)
            log.info("[BIOS-SYNC] %s: %s; failed: %s", slug,
                     [(c.kind, c.name) for c in done], failed)
            return done, failed

    def _apply(self, server, slug, change, download):
        if change.kind == RENAMED:
            self._rename(server, slug, change)
        elif change.kind == REMOVED:
            change.path.unlink()
            self._record.update(slug, drop=(change.name,))
        elif change.kind == ADDED:
            return download(change.name, None)
        else:
            entry = self._record.of(slug).get(change.name)
            if (change.path.stat().st_size
                    and not (entry and not entry.get('adopted')
                             and self._untouched(change.path, entry))):
                self._keep(slug, change.path)
            return download(change.name, change.path)
        return True

    @staticmethod
    def _keep(slug, path):
        """A copy of a file that isn't RomM's, before RomM's takes its place."""
        folder = paths.machine_dir() / 'replaced_bios' / slug
        folder.mkdir(parents=True, exist_ok=True)
        copy, n = folder / path.name, 1
        while copy.exists():
            copy, n = folder / f'{path.name}.{n}', n + 1
        part = copy.with_name(f'.{copy.name}.part')
        try:
            shutil.copy2(path, part)
            os.replace(part, copy)
        finally:
            part.unlink(missing_ok=True)
        log.info("[BIOS-SYNC] %s: kept a copy of %s in %s", slug, path.name, folder)
