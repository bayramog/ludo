"""Installation-bound save artifacts, independent of either application shell.

These envelopes are not RomM's legacy save wire format. An installation adapter
must supply exact identity and compatibility evidence before using them.
Shared cards/disks require a format-aware adapter, never a whole-file fallback.
"""

import contextlib
from dataclasses import asdict, dataclass
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import shutil
import stat
import tempfile
from typing import Callable
import uuid
import zipfile

from .process_lock import ProcessLock


_RESERVED_NAMES = {'CON', 'PRN', 'AUX', 'NUL', 'CONIN$', 'CONOUT$'} | {
    prefix + digit for prefix in ('COM', 'LPT') for digit in '123456789\u00b9\u00b2\u00b3'
}


def portable_member(name):
    """Validate one member on both Windows and POSIX, regardless of this host."""
    if not isinstance(name, str):
        raise ValueError('Save member must be a string')
    parts = name.removesuffix('/').split('/')
    if (not name or '\\' in name or PureWindowsPath(name).drive
            or any(p in ('', '.', '..') or p.endswith((' ', '.'))
                   or any(c in p for c in '<>:"|?*') or any(ord(c) < 32 for c in p)
                   or p.split('.')[0].rstrip(' ').upper() in _RESERVED_NAMES for p in parts)):
        raise ValueError(f'unsafe save member: {name!r}')
    return PurePosixPath(*parts)


def require_idle(writing):
    if writing():
        raise RuntimeError('Owning emulator is running; close it before restoring')


def _path_key(path):
    return os.path.normcase(str(Path(path).resolve()))


def _restore_lock(destination):
    key = hashlib.sha256(os.fsencode(_path_key(destination))).hexdigest()
    # These locks live next to user save files; remove them when the restore
    # finishes or aborts so the save directory is not left with leftovers.
    return ProcessLock(Path(destination).parent / f'.ludo-restore-{key}.lock',
                       unlink_on_release=True)


def _auxiliary_name(path):
    name = Path(path).name
    return name if len(os.fsencode(name)) <= 160 else hashlib.sha256(os.fsencode(name)).hexdigest()


def _is_link(path):
    if path.is_symlink():
        return True
    try:
        attributes = getattr(path.lstat(), 'st_file_attributes', 0)
    except FileNotFoundError:
        return False
    return bool(attributes & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0))


def _durable_backup_file(source, destination):
    shutil.copyfile(source, destination)
    # Flush with write access before copy2-style metadata makes a backup
    # read-only. Windows cannot fsync a read-only handle.
    with Path(destination).open('rb+') as stream:
        os.fsync(stream.fileno())
    shutil.copystat(source, destination)
    return destination


@contextlib.contextmanager
def staged_file(destination, writing=lambda: False, backup_prefix='.backup-',
                replace_existing=True):
    """Stage a file, retain a unique backup, then atomically replace its name.

    The caller raises if downloading/validation fails. Transfer and backup
    errors leave the original in place. Recheck ownership after the transfer.
    """
    destination = Path(destination)
    require_idle(writing)
    destination.parent.mkdir(parents=True, exist_ok=True)
    lock = _restore_lock(destination)
    if not lock.acquire():
        raise RuntimeError(f'Another restore owns {destination}')
    temporary = None
    try:
        if _is_link(destination):
            raise ValueError(f'refusing symlink restore destination: {destination}')
        fd, name = tempfile.mkstemp(prefix='.ludo-save-',
                                    suffix='.part', dir=destination.parent)
        os.close(fd)
        temporary = Path(name)
        yield temporary
        with temporary.open('rb+') as source:
            os.fsync(source.fileno())
        require_idle(writing)
        if _is_link(destination):
            raise ValueError(f'refusing symlink restore destination: {destination}')
        if destination.exists():
            if not replace_existing:
                raise FileExistsError(f'Restore copy destination is occupied: {destination}')
            backup = destination.with_name(_auxiliary_name(destination) + backup_prefix + uuid.uuid4().hex)
            shutil.copy2(destination, backup)
            with backup.open('rb+') as source:
                os.fsync(source.fileno())
        require_idle(writing)
        if replace_existing:
            os.replace(temporary, destination)
        else:
            # Unlike replace, link fails atomically if another writer took the slot.
            os.link(temporary, destination)
    finally:
        try:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        finally:
            lock.release()


def restore_roots(archive, destinations, backup_dir=None, writing=lambda: False,
                  removals=(), selected_only=False):
    """Validate/stage ALL owned subtrees before changing any live directory.

    Backups are kept even when backup_dir is omitted. A failed swap attempts
    rollback of every earlier swap and reports recovery failures. This is not
    a filesystem-wide atomic operation; callers must exclude emulator launches.
    """
    require_idle(writing)
    files = []
    directories = []
    seen = set()
    spellings = {}
    for info in archive.infolist():
        # ZipInfo normalizes backslashes on Windows; validate the wire spelling.
        path = portable_member(info.orig_filename)
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise ValueError(f'symlink in save archive: {info.filename}')
        key = str(path).casefold()
        if key in seen:
            raise ValueError(f'duplicate save member: {info.filename}')
        seen.add(key)
        for depth in range(1, len(path.parts) + 1):
            prefix = '/'.join(path.parts[:depth])
            existing = spellings.setdefault(prefix.casefold(), prefix)
            if existing != prefix:
                raise ValueError(f'case-colliding save member: {info.filename}')
        root = next((r for r in destinations
                     if info.filename.startswith(r + '/')), None)
        if root is None:
            if info.is_dir() and info.filename.rstrip('/') in destinations:
                directories.append((info.filename.rstrip('/'), ''))
                continue
            if selected_only:
                continue
            raise ValueError(f'unowned save member: {info.filename}')
        if info.is_dir():
            directories.append((root, info.filename[len(root) + 1:].rstrip('/')))
        else:
            files.append((root, info.filename[len(root) + 1:], info))
    if not files:
        raise ValueError('archive contained no save files')
    destinations = {r: Path(p) for r, p in destinations.items()}
    targets = list(destinations.values()) + [Path(p) for p in removals]
    resolved = [Path(_path_key(p)) for p in targets]
    if (len(set(resolved)) != len(targets)
            or any(a in b.parents for a in resolved for b in resolved if a != b)):
        raise ValueError('overlapping save destinations')
    represented = {root for root, _, _ in files} | {root for root, _ in directories}
    if set(destinations) - represented:
        raise ValueError('archive missing an owned save root')
    if backup_dir is not None:
        backup_path = Path(_path_key(backup_dir))
        if any(p == backup_path or p in backup_path.parents for p in resolved):
            raise ValueError('backup directory overlaps a save destination')
    staged, backups, applied = {}, {}, []
    locks = contextlib.ExitStack()
    try:
        for target in sorted(targets):
            target.parent.mkdir(parents=True, exist_ok=True)
            lock = _restore_lock(target)
            if not lock.acquire():
                raise RuntimeError(f'Another restore owns {target}')
            locks.callback(lock.release)
            if _is_link(target):
                raise ValueError(f'refusing symlink restore destination: {target}')
        for root, target in destinations.items():
            staged[root] = Path(tempfile.mkdtemp(prefix='.ludo-save-',
                                                dir=target.parent))
        for root, relative in directories:
            if relative:
                staged[root].joinpath(*portable_member(relative).parts).mkdir(
                    parents=True, exist_ok=True)
        for root, relative, info in files:
            out = staged[root].joinpath(*portable_member(relative).parts)
            out.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, out.open('wb') as sink:
                shutil.copyfileobj(source, sink)
                sink.flush()
                os.fsync(sink.fileno())
        # Copy, don't move: backup failure cannot remove the live save.
        for target in targets:
            if target.exists():
                parent = Path(backup_dir) if backup_dir else target.parent
                parent.mkdir(parents=True, exist_ok=True)
                name = _auxiliary_name(target) if backup_dir else f'.{_auxiliary_name(target)}'
                backup = parent / f'{name}.backup-{uuid.uuid4().hex}'
                shutil.copytree(target, backup, symlinks=True,
                                copy_function=_durable_backup_file)
                backups[target] = backup
        require_idle(writing)
        for target in targets:
            require_idle(writing)
            if _is_link(target):
                raise ValueError(f'refusing symlink restore destination: {target}')
            retired = target.with_name(f'.{_auxiliary_name(target)}.previous-{uuid.uuid4().hex}')
            if target.exists():
                os.replace(target, retired)
            applied.append((target, retired))
            root = next((r for r, p in destinations.items() if p == target), None)
            if root is not None:
                os.replace(staged[root], target)
    except BaseException as error:
        rollback_errors = []
        for target, retired in reversed(applied):
            try:
                if target.exists():
                    shutil.rmtree(target)
                if retired.exists():
                    os.replace(retired, target)
            except OSError as rollback_error:
                rollback_error.add_note(f'Original save retained at {retired}')
                rollback_errors.append(rollback_error)
        if rollback_errors:
            raise BaseExceptionGroup('Save restore and rollback failed',
                                     [error, *rollback_errors])
        raise
    else:
        for _, retired in applied:
            if retired.exists():
                shutil.rmtree(retired)
    finally:
        try:
            for folder in staged.values():
                if folder.exists():
                    shutil.rmtree(folder)
        finally:
            locks.close()
    return backups


@dataclass(frozen=True)
class SaveIdentity:
    rom_file_id: int
    member: str
    installation_id: str
    runtime: str
    runtime_version: str
    core: str
    core_version: str
    kind: str
    slot: str
    format: str
    os: str

    def __post_init__(self):
        portable_member(self.member)
        if (type(self.rom_file_id) is not int or self.rom_file_id <= 0
                or self.kind not in ('save', 'state')
                or any(not isinstance(v, str) or not v
                       for k, v in asdict(self).items() if k != 'rom_file_id')):
            raise ValueError('Save identity requires exact member, installation and versions')


@dataclass(frozen=True)
class SaveArtifact:
    identity: SaveIdentity
    payload: bytes
    digest: str


class FileSaveAdapter:
    """One explicitly owned file. No filename/title heuristics or shared disks.

    Cross-OS use requires an adapter's evidenced OS pair. Version equality is
    deliberately conservative; migrations belong to format-specific adapters.
    """
    def __init__(self, identity: SaveIdentity, path: Path,
                 writing: Callable[[], bool], *, exclusive=False,
                 compatible_os=frozenset()):
        if not exclusive:
            raise ValueError('Shared cards, HDD/userdata and containers need a format-aware adapter')
        self.identity = identity
        self.path = Path(path)
        self.writing = writing
        self.compatible_os = frozenset(compatible_os)

    def discover(self):
        require_idle(self.writing)
        return self.identity if self.path.is_file() else None

    def pack(self, destination):
        require_idle(self.writing)
        data = self._payload()
        require_idle(self.writing)
        artifact = SaveArtifact(self.identity, data, hashlib.sha256(data).hexdigest())
        with staged_file(destination) as staged:
            with zipfile.ZipFile(staged, 'w', zipfile.ZIP_DEFLATED) as archive:
                archive.writestr(zipfile.ZipInfo('identity.json'), json.dumps(
                    {'schema': 1, 'identity': asdict(self.identity),
                     'sha256': artifact.digest}, sort_keys=True))
                archive.writestr(zipfile.ZipInfo('payload'), data)
        return artifact

    def _payload(self):
        if _is_link(self.path):
            raise ValueError(f'symlink in owned save path: {self.path}')
        return self.path.read_bytes()

    @staticmethod
    def read(source):
        with zipfile.ZipFile(source) as archive:
            if sorted(archive.namelist()) != ['identity.json', 'payload']:
                raise ValueError('Not a versioned Ludo save artifact')
            manifest = json.loads(archive.read('identity.json'))
            if manifest.get('schema') != 1:
                raise ValueError('Unsupported save artifact schema')
            identity = SaveIdentity(**manifest['identity'])
            data = archive.read('payload')
            digest = hashlib.sha256(data).hexdigest()
            if digest != manifest.get('sha256'):
                raise ValueError('Save artifact content hash mismatch')
            return SaveArtifact(identity, data, digest)

    def compatibility(self, artifact):
        source, target = artifact.identity, self.identity
        # Installation identity records provenance, but does not prevent an
        # explicit restore to another selected installation of the same member.
        for key in ('rom_file_id', 'member', 'runtime', 'runtime_version', 'core',
                    'core_version', 'kind', 'slot', 'format'):
            if getattr(source, key) != getattr(target, key):
                raise ValueError(f'Incompatible {target.kind}: {key} differs')
        if source.os != target.os and not {source.os, target.os} <= self.compatible_os:
            raise ValueError('Cross-OS compatibility has no adapter evidence')
        return True

    def restore(self, source):
        artifact = self.read(source)
        self.compatibility(artifact)
        with staged_file(self.path, self.writing) as staged:
            staged.write_bytes(artifact.payload)
        return self.path


class DirectorySaveAdapter(FileSaveAdapter):
    """One owned per-game directory, never an entire shared emulator data root."""
    def discover(self):
        require_idle(self.writing)
        return self.identity if self.path.is_dir() else None

    def _payload(self):
        if _is_link(self.path) or not self.path.is_dir():
            raise ValueError(f'not an owned save directory: {self.path}')
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as archive:
            for path in sorted(self.path.rglob('*')):
                if _is_link(path):
                    raise ValueError(f'symlink in owned save directory: {path}')
                relative = path.relative_to(self.path).as_posix()
                portable_member(relative)
                name = f'save/{relative}'
                if path.is_dir():
                    archive.writestr(zipfile.ZipInfo(name + '/'), b'')
                else:
                    archive.writestr(zipfile.ZipInfo(name), path.read_bytes())
        return stream.getvalue()

    def restore(self, source):
        artifact = self.read(source)
        self.compatibility(artifact)
        with zipfile.ZipFile(io.BytesIO(artifact.payload)) as archive:
            restore_roots(archive, {'save': self.path}, writing=self.writing)
        return self.path


def replace_artifacts(artifacts, backup=False, overwrite=True, writing=lambda: False):
    """Stage every byte before replacement; roll back a failed paired write.

    Each rename is atomic, but a state and its PNG are not a filesystem
    transaction. Recovery copies remain available if rollback itself fails.
    None removes an obsolete artifact; overwrite=False exclusively creates
    copies. Failed rollback retains the staging directories with originals.
    """
    destinations = [Path(p) for p in artifacts]
    if not destinations:
        return
    require_idle(writing)
    if len({_path_key(dest) for dest in destinations}) != len(destinations):
        raise ValueError('duplicate artifact destinations')
    for dest in destinations:
        portable_member(dest.name)
    for dest in destinations:
        dest.parent.mkdir(parents=True, exist_ok=True)
    folders, staged, originals, written = {}, {}, {}, []
    keep_recovery = False
    locks = contextlib.ExitStack()
    try:
        for dest in sorted(destinations, key=_path_key):
            lock = _restore_lock(dest)
            if not lock.acquire():
                raise RuntimeError(f'Another restore owns {dest}')
            locks.callback(lock.release)
        for i, (dest, data) in enumerate(zip(destinations, artifacts.values())):
            if _is_link(dest):
                raise ValueError(f'refusing symlink restore destination: {dest}')
            if dest.parent not in folders:
                folders[dest.parent] = Path(tempfile.mkdtemp(
                    prefix='.ludo-restore-', dir=dest.parent))
            stage = folders[dest.parent]
            if dest.exists():
                if not overwrite:
                    raise FileExistsError(f"Restore copy already exists: {dest}")
                originals[dest] = stage / f'{i}.original'
                shutil.copy2(dest, originals[dest])
            if data is not None:
                staged[dest] = stage / f'{i}.new'
                with staged[dest].open('wb') as f:
                    f.write(data)
                    f.flush()
                    os.fsync(f.fileno())
                if dest in originals:
                    shutil.copymode(originals[dest], staged[dest])
        for dest, original in originals.items():
            prefix = '.local-' if backup else '.backup-'
            with tempfile.NamedTemporaryFile(prefix=_auxiliary_name(dest)[:30] + prefix,
                                             dir=dest.parent, delete=False) as f:
                recovery = Path(f.name)
            shutil.copy2(original, recovery)
            with recovery.open('rb+') as stream:
                os.fsync(stream.fileno())
        try:
            require_idle(writing)
            for dest, data in zip(destinations, artifacts.values()):
                if _is_link(dest):
                    raise ValueError(f'refusing symlink restore destination: {dest}')
                if data is None:
                    if not overwrite:
                        continue
                    dest.unlink(missing_ok=True)
                elif not overwrite:
                    if os.name == 'nt':
                        # Windows rename refuses an existing destination, even on FAT.
                        os.rename(staged[dest], dest)
                    else:
                        os.link(staged[dest], dest)
                else:
                    os.replace(staged[dest], dest)
                written.append(dest)
        except (OSError, RuntimeError, ValueError) as write_error:
            failures = []
            for dest in reversed(written):
                try:
                    if dest in originals:
                        os.replace(originals[dest], dest)
                    else:
                        dest.unlink(missing_ok=True)
                except OSError as error:
                    failures.append(f"{dest}: {error}; original: {originals.get(dest)}")
            if failures:
                keep_recovery = True
                raise OSError("Restore rollback failed; retained recovery directories "
                              f"{list(folders.values())}: {'; '.join(failures)}") from write_error
            raise
    finally:
        try:
            if not keep_recovery:
                for folder in folders.values():
                    shutil.rmtree(folder)
        finally:
            locks.close()
