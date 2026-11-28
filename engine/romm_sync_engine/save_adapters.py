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
import tempfile
from typing import Callable
import uuid
import zipfile

from .process_lock import ProcessLock


def portable_member(name):
    """Validate one member on both Windows and POSIX, regardless of this host."""
    if not isinstance(name, str):
        raise ValueError('Save member must be a string')
    parts = name.removesuffix('/').split('/')
    if (not name or '\\' in name or PureWindowsPath(name).drive
            or any(p in ('', '.', '..') or p.endswith((' ', '.'))
                   or any(c in p for c in '<>:"|?*') or any(ord(c) < 32 for c in p)
                   or PureWindowsPath(p).is_reserved() for p in parts)):
        raise ValueError(f'unsafe save member: {name!r}')
    return PurePosixPath(*parts)


def require_idle(writing):
    if writing():
        raise RuntimeError('Owning emulator is running; close it before restoring')


@contextlib.contextmanager
def staged_file(destination, writing=lambda: False, backup_prefix='.backup-',
                replace_existing=True):
    """Stage a file, retain a unique backup, then atomically replace its name.

    The caller raises if downloading/validation fails. Errors leave the original
    in place. Recheck ownership after the potentially long transfer.
    """
    destination = Path(destination)
    require_idle(writing)
    destination.parent.mkdir(parents=True, exist_ok=True)
    lock = ProcessLock(destination.with_name(destination.name + '.restore.lock'))
    if not lock.acquire():
        raise RuntimeError(f'Another restore owns {destination}')
    temporary = None
    try:
        if destination.is_symlink():
            raise ValueError(f'refusing symlink restore destination: {destination}')
        fd, name = tempfile.mkstemp(prefix=f'.{destination.name}-',
                                    suffix='.part', dir=destination.parent)
        os.close(fd)
        temporary = Path(name)
        yield temporary
        with temporary.open('rb+') as source:
            os.fsync(source.fileno())
        require_idle(writing)
        if destination.exists():
            if not replace_existing:
                raise FileExistsError(f'Restore copy destination is occupied: {destination}')
            backup = destination.with_name(destination.name + backup_prefix + uuid.uuid4().hex)
            shutil.copy2(destination, backup)
            with backup.open('rb+') as source:
                os.fsync(source.fileno())
        require_idle(writing)
        os.replace(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        lock.release()


def restore_roots(archive, destinations, backup_dir=None, writing=lambda: False,
                  removals=(), selected_only=False):
    """Validate/stage ALL owned subtrees before changing any live directory.

    Backups are kept even when backup_dir is omitted. On a failed swap all
    earlier swaps are rolled back. Multi-directory restore is recoverable, not
    a filesystem-wide atomic operation; callers must exclude emulator launches.
    """
    require_idle(writing)
    files = []
    seen = set()
    spellings = {}
    for info in archive.infolist():
        path = portable_member(info.filename)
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
                continue
            if selected_only:
                continue
            raise ValueError(f'unowned save member: {info.filename}')
        if not info.is_dir():
            files.append((root, info.filename[len(root) + 1:], info))
    if not files:
        raise ValueError('archive contained no save files')
    destinations = {r: Path(p) for r, p in destinations.items()}
    targets = list(destinations.values()) + [Path(p) for p in removals]
    resolved = [p.resolve() for p in targets]
    if (len(set(resolved)) != len(targets)
            or any(a in b.parents for a in resolved for b in resolved if a != b)):
        raise ValueError('overlapping save destinations')
    staged, backups, applied = {}, {}, []
    locks = []
    try:
        for target in sorted(targets):
            target.parent.mkdir(parents=True, exist_ok=True)
            key = hashlib.sha256(os.fsencode(target.resolve())).hexdigest()
            lock = ProcessLock(target.parent.parent / f'.ludo-restore-{key}.lock')
            if not lock.acquire():
                raise RuntimeError(f'Another restore owns {target}')
            locks.append(lock)
            if target.is_symlink():
                raise ValueError(f'refusing symlink restore destination: {target}')
        for root, target in destinations.items():
            staged[root] = Path(tempfile.mkdtemp(prefix=f'.{target.name}-',
                                                dir=target.parent))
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
                name = target.name if backup_dir else f'.{target.name}'
                backup = parent / f'{name}.backup-{uuid.uuid4().hex}'
                shutil.copytree(target, backup, symlinks=True)
                backups[target] = backup
        require_idle(writing)
        for target in targets:
            require_idle(writing)
            retired = target.with_name(target.name + f'.previous-{uuid.uuid4().hex}')
            if target.exists():
                os.replace(target, retired)
            applied.append((target, retired))
            root = next((r for r, p in destinations.items() if p == target), None)
            if root is not None:
                os.replace(staged[root], target)
    except BaseException:
        for target, retired in reversed(applied):
            if target.exists():
                shutil.rmtree(target)
            if retired.exists():
                os.replace(retired, target)
        raise
    else:
        for _, retired in applied:
            if retired.exists():
                shutil.rmtree(retired)
    finally:
        for folder in staged.values():
            if folder.exists():
                shutil.rmtree(folder)
        for lock in reversed(locks):
            lock.release()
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
        if self.path.is_symlink():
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
        if self.path.is_symlink() or not self.path.is_dir():
            raise ValueError(f'not an owned save directory: {self.path}')
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as archive:
            for path in sorted(self.path.rglob('*')):
                if path.is_symlink():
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
