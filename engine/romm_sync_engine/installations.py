"""Installation identity, separate from account profiles and shell deployment.

Future frontend integrations implement these contracts in shared Python code,
not in the Electron/Decky transports. Registration is not a support claim.
"""
import json
import ntpath
import os
import re
import sys
import tempfile
from contextlib import contextmanager
from dataclasses import asdict, dataclass, fields as dataclass_fields
from pathlib import Path, PureWindowsPath
from typing import Literal, Protocol

from . import paths
from .process_lock import ProcessLock

Frontend = Literal['legacy', 'retrobat', 'es-de']
Owner = Literal['user', 'retrobat', 'emudeck']
State = Literal['unknown', 'unsupported', 'available']
Evidence = Literal['none', 'automated', 'live']


@dataclass(frozen=True)
class Capability:
    state: State = 'unknown'
    evidence: Evidence = 'none'
    reason: str = 'Integration has not been validated.'

    def __post_init__(self):
        if self.state not in ('unknown', 'unsupported', 'available'):
            raise ValueError('invalid capability state')
        if self.evidence not in ('none', 'automated', 'live') or not self.reason:
            raise ValueError('capability needs an evidence state and reason')
        if self.state == 'available' and self.evidence == 'none':
            raise ValueError('available capability needs evidence')


@dataclass(frozen=True)
class InstallationProfile:
    id: str
    name: str
    frontend: Frontend
    installer_owner: Owner
    runtime: str
    root: str
    roms: str
    saves: str
    states: str
    metadata: str

    def __post_init__(self):
        if not isinstance(self.id, str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,31}', self.id):
            raise ValueError('invalid installation id')
        paths._validate_directory_name(self.id)
        if self.frontend not in ('legacy', 'retrobat', 'es-de'):
            raise ValueError('invalid frontend')
        if (self.id == 'legacy') != (self.frontend == 'legacy'):
            raise ValueError('legacy identity is reserved for the existing installation')
        if self.installer_owner not in ('user', 'retrobat', 'emudeck'):
            raise ValueError('invalid installer owner')
        if any(not isinstance(value, str) or not value.strip()
               for value in (self.name, self.runtime)):
            raise ValueError('name and runtime are required')
        for field in ('root', 'roms', 'saves', 'states', 'metadata'):
            value = getattr(self, field)
            if not isinstance(value, str) or not value or '\0' in value:
                raise ValueError(f'{field} must be an absolute path')
            windows = PureWindowsPath(value)
            if not (Path(value).is_absolute() or windows.is_absolute()):
                raise ValueError(f'{field} must be an absolute path')
            if windows.is_absolute():
                drive = windows.drive
                if (drive.startswith('\\\\.\\')
                        or (drive.startswith('\\\\?\\')
                            and not re.fullmatch(r'[A-Za-z]:', drive[4:])
                            and not drive[4:].upper().startswith('UNC\\'))):
                    raise ValueError(f'{field} uses an unsupported Windows namespace')
                for part in windows.parts[1:]:
                    if part not in ('.', '..'):
                        paths._validate_directory_name(part)

    def require_connected(self):
        # Never mkdir a disconnected removable installation or discover a
        # different frontend when an explicitly selected root is unavailable.
        if not Path(self.root).is_dir():
            raise FileNotFoundError(f'Installation {self.id} is disconnected: {self.root}')

    def state_dir(self, account: str) -> Path:
        paths._validate_profile(account)
        return paths.machine_dir() / 'installations' / self.id / 'profiles' / account


class LaunchAdapter(Protocol):
    capability: Capability

    def launch(self, profile: InstallationProfile, rom_id: int, rom: Path) -> None: ...


class SaveAdapter(Protocol):
    capability: Capability

    def destinations(self, profile: InstallationProfile, rom_id: int) -> tuple[Path, Path]: ...


class MetadataAdapter(Protocol):
    capability: Capability

    def export(self, profile: InstallationProfile, rom_id: int, metadata: dict) -> None: ...


@dataclass(frozen=True)
class AdapterContracts:
    launch: LaunchAdapter
    saves: SaveAdapter
    metadata: MetadataAdapter

    def require(self, profile: InstallationProfile, operation: str):
        profile.require_connected()
        if operation not in ('launch', 'saves', 'metadata'):
            raise ValueError('invalid adapter operation')
        adapter = getattr(self, operation)
        if adapter.capability.state != 'available':
            raise NotImplementedError(f'{profile.id}: {operation}: {adapter.capability.reason}')
        return adapter


def capabilities(profile: InstallationProfile) -> dict:
    # Concrete integrations are deliberately separate issues. Do not infer
    # support from a frontend name, installer ownership or emulator inventory.
    return {key: asdict(Capability()) for key in ('launch', 'saves', 'metadata')}


class InstallationStore:
    """Versioned inventory with atomic replacement and a rollback snapshot."""

    def __init__(self, directory: Path):
        self.directory = Path(directory)
        self.file = self.directory / 'installations.json'
        self.backup = self.directory / 'installations.rollback.json'

    def _decode(self, data: bytes):
        value = json.loads(data)
        if (not isinstance(value, dict) or type(value.get('version')) is not int or value['version'] != 1
                or not isinstance(value.get('profiles'), list)):
            raise ValueError('unsupported installation schema')
        names = {field.name for field in dataclass_fields(InstallationProfile)}
        if any(not isinstance(entry, dict) or set(entry) != names
               or any(not isinstance(item, str) for item in entry.values())
               for entry in value['profiles']):
            raise ValueError('invalid installation profile')
        entries = [InstallationProfile(**entry) for entry in value['profiles']]
        if len({p.id for p in entries}) != len(entries):
            raise ValueError('duplicate installation id')
        # Configuration is keyed by id; destinations must not overlap either.
        # normcase on the host is insufficient for simulated Windows paths.
        def normalized(value):
            if sys.platform == 'win32' or not PureWindowsPath(value).is_absolute():
                value = str(Path(value).resolve())
            if PureWindowsPath(value).is_absolute():
                value = ntpath.normpath(value)
                # Extended-length spellings address the same files as ordinary
                # drive/UNC paths, including paths reached through junctions.
                if value.startswith('\\\\?\\'):
                    value = value[4:]
                    if value[:4].upper() == 'UNC\\':
                        value = '\\\\' + value[4:]
                return value.casefold().rstrip('\\') + '\\'
            return value.rstrip('/') + '/'
        fields = ('roms', 'saves', 'states', 'metadata')
        def overlaps(a, b):
            return a.startswith(b) or b.startswith(a)
        for index, profile in enumerate(entries):
            if profile.id != 'legacy':
                destinations = [normalized(getattr(profile, field)) for field in fields]
                config = normalized(str(self.directory.resolve()))
                if any(overlaps(destination, config) for destination in destinations):
                    raise ValueError('destinations overlap installation configuration')
                for position, destination in enumerate(destinations):
                    if any(overlaps(destination, previous)
                           for previous in destinations[:position]):
                        raise ValueError('overlapping destinations within installation')
            for other in entries[:index]:
                for field in fields:
                    for other_field in fields:
                        a = normalized(getattr(profile, field))
                        b = normalized(getattr(other, other_field))
                        if overlaps(a, b):
                            raise ValueError(f'overlapping {field}/{other_field} destinations')
        return entries

    def load(self) -> list[InstallationProfile]:
        try:
            data = self.file.read_bytes()
        except FileNotFoundError:
            return []
        return self._decode(data)

    def _write(self, target: Path, data: bytes):
        fd, tmp = tempfile.mkstemp(prefix='.installations-', dir=self.directory)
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
            os.replace(tmp, target)
        finally:
            Path(tmp).unlink(missing_ok=True)

    @contextmanager
    def _locked(self):
        lock = ProcessLock(self.directory / 'installations.lock')
        if not lock.acquire():
            raise RuntimeError('Installation inventory is being updated by another process')
        try:
            yield
        finally:
            lock.release()

    def _commit(self, profiles: list[InstallationProfile]):
        data = json.dumps({'version': 1, 'profiles': [asdict(p) for p in profiles]},
                          ensure_ascii=False, indent=2).encode('utf-8')
        self._decode(data)
        old = self.file.read_bytes() if self.file.exists() else b'{"version":1,"profiles":[]}'
        self._decode(old)
        previous_backup = self.backup.read_bytes() if self.backup.exists() else None
        self._write(self.backup, old)
        try:
            self._write(self.file, data)
        except OSError:
            if previous_backup is None:
                self.backup.unlink()
            else:
                self._write(self.backup, previous_backup)
            raise

    def save(self, profiles: list[InstallationProfile]):
        self.directory.mkdir(parents=True, exist_ok=True)
        with self._locked():
            self._commit(profiles)

    def register(self, profile: InstallationProfile):
        profile.require_connected()
        self.directory.mkdir(parents=True, exist_ok=True)
        with self._locked():
            inventory = self.load()
            if any(p.id == profile.id for p in inventory):
                raise ValueError(f'Installation already registered: {profile.id}')
            self._commit([*inventory, profile])

    def rollback(self):
        with self._locked():
            data = self.backup.read_bytes()
            self._decode(data)
            self._write(self.file, data)

    def migrate_legacy(self, settings, runtime_root: Path):
        """Reference effective legacy paths; never move or rewrite settings.

        The existing emulator remains authoritative for save/state discovery.
        These inventory paths are not advertised as verified adapter support.
        """
        library = paths.library_dir()
        def effective(section, key, default):
            value = settings.get(section, key, '') or str(default)
            if PureWindowsPath(value).is_absolute():
                return value
            return str(Path(value).expanduser().absolute())
        profile = InstallationProfile(
            'legacy', 'Existing installation', 'legacy', 'user', 'legacy',
            str(runtime_root),
            effective('Download', 'rom_directory', library / 'roms'),
            effective('Download', 'save_directory', library / 'saves'),
            effective('RetroArch', 'savestate_directory', library / 'states'),
            str(library / 'metadata'))
        self.directory.mkdir(parents=True, exist_ok=True)
        with self._locked():
            inventory = self.load()
            if any(entry.id == 'legacy' for entry in inventory):
                return inventory
            inventory = [*inventory, profile]
            self._commit(inventory)
            return inventory


def select(profile: InstallationProfile):
    profile.require_connected()
    paths.set_installation(profile)
