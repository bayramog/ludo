"""Shared installation contracts; no frontend/emulator support is inferred."""
import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from ludo_app.backend import LudoBackend
from romm_sync_engine import paths, profiles
from romm_sync_engine.installations import (
    AdapterContracts, Capability, InstallationProfile, InstallationStore,
    capabilities, select,
)
from romm_sync_engine.process_lock import ProcessLock
from romm_sync_engine.sync_core import RetroArchInterface, SettingsManager


@pytest.fixture
def isolated(monkeypatch, tmp_path):
    for key in ('HOME', 'USERPROFILE', 'LOCALAPPDATA', 'APPDATA'):
        monkeypatch.setenv(key, str(tmp_path))
    for key, value in {'_app_id': 'ludo', '_installation': None,
                       '_profile': 'default', '_locked': False,
                       '_profile_locked': False}.items():
        monkeypatch.setattr(paths, key, value)
    return tmp_path


def profile(root, identifier='retrobat', frontend='retrobat', owner='retrobat'):
    root.mkdir(parents=True, exist_ok=True)
    return InstallationProfile(identifier, identifier, frontend, owner, 'retroarch',
                               str(root), str(root / 'roms'), str(root / 'saves'),
                               str(root / 'states'), str(root / 'metadata'))


def test_coexisting_installations_and_accounts_do_not_share_settings_or_saves(isolated):
    entries = [profile(isolated / 'RetroBat'),
               profile(isolated / 'ES-DE', 'standalone', 'es-de', 'user'),
               profile(isolated / 'EmuDeck', 'managed', 'es-de', 'emudeck')]
    store = InstallationStore(paths.machine_dir())
    store.save(entries)
    server = Path(__file__).resolve().parents[2] / 'desktop' / 'backend' / 'server.py'
    script = """
import json, runpy, sys
from pathlib import Path
runpy.run_path(sys.argv[1])
from romm_sync_engine import paths, profiles
from romm_sync_engine.sync_core import SettingsManager
entry = paths.installation()
manager = SettingsManager()
own = profiles.save_dirs('default')
destinations = []
if sys.argv[2] == 'write':
    manager.set('Emulators', 'selected_core', entry.id)
    manager.set('Game', 'same-name.rom', entry.id)
    account = profiles.create(entry.id)
    assert own != profiles.save_dirs(account)
    for kind in ('saves', 'states'):
        target = own[kind] / 'same-name.sav'
        target.parent.mkdir(parents=True)
        target.write_text(entry.id)
        destinations.append(str(target))
print(json.dumps({
    'config': str(manager.config_file), 'destinations': destinations,
    'roms': manager.get('Download', 'rom_directory'),
    'saves': manager.get('Download', 'save_directory'),
    'core': manager.get('Emulators', 'selected_core'),
    'game': manager.get('Game', 'same-name.rom'),
    'accounts': [p['name'] for p in profiles.load()['profiles']],
}))
"""
    def run(entry, operation):
        env = {**os.environ, 'PYTHONIOENCODING': 'utf-8',
               'LUDO_INSTALLATION': entry.id, 'LUDO_PROFILE': 'default'}
        result = subprocess.run([sys.executable, '-c', script, str(server), operation],
                                env=env, capture_output=True, text=True,
                                encoding='utf-8', timeout=30)
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout.splitlines()[-1])
    written = [run(entry, 'write') for entry in entries]
    assert len({result['config'] for result in written}) == 3
    for entry, previous in zip(entries, written):
        loaded = run(entry, 'read')
        assert loaded['config'] == previous['config']
        assert loaded['core'] == loaded['game'] == entry.id
        assert loaded['roms'] == entry.roms
        assert loaded['saves'] == str(Path(entry.saves) / 'default')
        assert loaded['accounts'] == ['', entry.id]
        for destination in previous['destinations']:
            assert Path(destination).read_text() == entry.id
    select(entries[0])
    SettingsManager()
    with pytest.raises(RuntimeError, match='before resolving'):
        select(entries[1])


def test_legacy_migration_and_rollback_preserve_literal_paths_and_bytes(isolated):
    settings = SettingsManager()
    settings.set('Download', 'rom_directory', str(isolated / 'ROM 東京 %50'))
    settings.set('Download', 'save_directory', str(isolated / 'Existing saves'))
    settings.set('RetroArch', 'savestate_directory', str(isolated / 'Existing states'))
    settings.config_file.write_bytes(settings.config_file.read_bytes().replace(b'\n', b'\r\n'))
    settings.load_settings()
    before = settings.config_file.read_bytes()
    assert b'\r\n' in before
    old_dir, old_library = paths.config_dir(), paths.library_dir()
    store = InstallationStore(paths.machine_dir())
    entry, = store.migrate_legacy(settings, isolated)
    assert entry.roms == settings.get('Download', 'rom_directory')
    assert entry.saves == settings.get('Download', 'save_directory')
    assert entry.states == settings.get('RetroArch', 'savestate_directory')
    assert store.migrate_legacy(settings, isolated) == [entry]
    store.rollback()
    assert store.load() == []
    assert settings.config_file.read_bytes() == before
    assert (paths.config_dir(), paths.library_dir()) == (old_dir, old_library)
    assert profiles.save_dirs('default') is None


def test_migration_into_existing_inventory_can_be_rolled_back(isolated):
    store = InstallationStore(paths.machine_dir())
    entry = profile(isolated / 'RetroBat')
    store.register(entry)
    settings = SettingsManager()
    before = settings.config_file.read_bytes()
    migrated = store.migrate_legacy(settings, isolated)
    assert [entry.id for entry in migrated] == ['retrobat', 'legacy']
    assert store.migrate_legacy(settings, isolated) == migrated
    store.rollback()
    assert store.load() == [entry]
    assert settings.config_file.read_bytes() == before


def test_removing_account_does_not_delete_other_accounts_save_destinations(isolated):
    entry = profile(isolated / 'a')
    select(entry)
    SettingsManager()
    account = profiles.create('Other account')
    for identifier in ('default', account):
        for directory in profiles.save_dirs(identifier).values():
            directory.mkdir(parents=True)
            (directory / 'same-name.sav').write_text(identifier)
    profiles.remove(account, delete_saves=True)
    for directory in profiles.save_dirs('default').values():
        assert (directory / 'same-name.sav').read_text() == 'default'
    assert all(not directory.exists() for directory in profiles.save_dirs(account).values())


def test_discarding_unused_account_keeps_installation_save_roots(isolated):
    entry = profile(isolated / 'a')
    select(entry)
    SettingsManager()
    account = profiles.create('Unused')
    for directory in (entry.saves, entry.states):
        Path(directory).mkdir()
    profiles.discard(account)
    assert profiles.resolve('default')['id'] == 'default'
    assert profiles.get(profiles.load(), account) is None
    assert all(Path(directory).is_dir() for directory in (entry.saves, entry.states))


@pytest.mark.parametrize('target', ['installations.json', 'installations.rollback.json'])
def test_failed_write_keeps_inventory_and_recovers(isolated, monkeypatch, target):
    store = InstallationStore(isolated / 'inventory')
    first, second = profile(isolated / 'a'), profile(isolated / 'b', 'second')
    store.save([first])
    before = store.file.read_bytes()
    original = os.replace
    def fail(source, destination):
        if Path(destination).name == target:
            raise PermissionError('fixture destination busy')
        original(source, destination)
    monkeypatch.setattr(os, 'replace', fail)
    with pytest.raises(PermissionError):
        store.save([first, second])
    assert store.file.read_bytes() == before
    assert not list(store.directory.glob('.installations-*'))
    monkeypatch.setattr(os, 'replace', original)
    store.save([first, second])
    store.rollback()
    assert store.load() == [first]


def test_failed_update_preserves_last_successful_rollback(isolated, monkeypatch):
    store = InstallationStore(isolated / 'inventory')
    first, second = profile(isolated / 'a'), profile(isolated / 'b', 'second')
    store.save([first])
    store.save([first, second])
    original = os.replace
    def fail(source, destination):
        if Path(destination) == store.file:
            raise PermissionError('fixture inventory busy')
        original(source, destination)
    monkeypatch.setattr(os, 'replace', fail)
    with pytest.raises(PermissionError):
        store.save([second])
    monkeypatch.setattr(os, 'replace', original)
    assert store.load() == [first, second]
    store.rollback()
    assert store.load() == [first]


def test_locked_save_deletion_remains_explicit_and_retryable(isolated, monkeypatch):
    entry = profile(isolated / 'a')
    select(entry)
    SettingsManager()
    account = profiles.create('Other account')
    target = profiles.save_dirs(account)['saves']
    target.mkdir(parents=True)
    saved = target / 'same-name.sav'
    saved.write_text('progress')
    original = profiles.shutil.rmtree
    def fail(directory, *args, **kwargs):
        if Path(directory) == target:
            raise PermissionError('fixture save file locked')
        return original(directory, *args, **kwargs)
    monkeypatch.setattr(profiles.shutil, 'rmtree', fail)
    with pytest.raises(PermissionError):
        profiles.remove(account, delete_saves=True)
    assert profiles.get(profiles.load(), account)
    assert saved.read_text() == 'progress'
    monkeypatch.setattr(profiles.shutil, 'rmtree', original)
    profiles.remove(account, delete_saves=True)
    assert not target.exists()


@pytest.mark.parametrize('failure', ['corrupt', 'locked'])
def test_unreadable_installation_account_registry_is_not_reset(isolated, monkeypatch, failure):
    select(profile(isolated / 'a'))
    account = profiles.create('Keep this account')
    target = profiles._file()
    if failure == 'corrupt':
        target.write_text('not-json', encoding='utf-8')
    before = target.read_bytes()
    if failure == 'locked':
        original = Path.read_text
        def fail(path, *args, **kwargs):
            if path == target:
                raise PermissionError('fixture registry busy')
            return original(path, *args, **kwargs)
        monkeypatch.setattr(Path, 'read_text', fail)
    with pytest.raises(ValueError if failure == 'corrupt' else PermissionError):
        profiles.create('Must not replace the registry')
    assert target.read_bytes() == before
    if failure == 'locked':
        monkeypatch.setattr(Path, 'read_text', original)
        assert profiles.get(profiles.load(), account)


def test_inventory_contention_never_writes(isolated):
    store = InstallationStore(isolated / 'inventory')
    entry = profile(isolated / 'a')
    store.save([entry])
    before = store.file.read_bytes()
    lock = ProcessLock(store.directory / 'installations.lock')
    assert lock.acquire()
    try:
        with pytest.raises(RuntimeError, match='another process'):
            store.register(profile(isolated / 'b', 'second'))
        result = subprocess.run(
            [sys.executable, '-c',
             'import sys; from romm_sync_engine.installations import InstallationStore; '
             'InstallationStore(sys.argv[1]).rollback()', str(store.directory)],
            capture_output=True, text=True, encoding='utf-8', timeout=10)
        assert result.returncode != 0
        assert 'another process' in result.stderr
        assert store.file.read_bytes() == before
    finally:
        lock.release()


@pytest.mark.parametrize('field', ['saves', 'states', 'metadata'])
@pytest.mark.parametrize('destination', [r'c:\FIRST\SAVES\child',
                                       r'c:\FIRST\states\..\saves'])
def test_windows_destinations_reject_case_insensitive_and_nested_overlap(isolated, field, destination):
    a = InstallationProfile('first', 'First', 'es-de', 'user', 'retroarch',
                            r'C:\First', r'C:\First\roms', r'C:\First\saves',
                            r'C:\First\states', r'C:\First\metadata')
    b = replace(a, id='second', root=r'D:\Second', saves=r'D:\Second\saves',
                states=r'D:\Second\states', metadata=r'D:\Second\metadata')
    b = replace(b, **{field: destination})
    with pytest.raises(ValueError, match='overlapping'):
        InstallationStore(isolated).save([a, b])


@pytest.mark.parametrize('ordinary,alias', [
    (r'C:\First\saves', r'\\?\C:\First\saves'),
    (r'\\server\share\saves', r'\\?\UNC\SERVER\SHARE\saves'),
    (r'\\server\share\saves', '//SERVER/share/saves'),
])
def test_windows_extended_and_unc_aliases_cannot_share_destinations(isolated, ordinary, alias):
    a = InstallationProfile('first', 'First', 'es-de', 'user', 'retroarch',
                            r'C:\First', r'C:\First\roms', ordinary,
                            r'C:\First\states', r'C:\First\metadata')
    b = InstallationProfile('second', 'Second', 'es-de', 'user', 'retroarch',
                            r'D:\Second', r'D:\Second\roms', r'D:\Second\saves',
                            alias, r'D:\Second\metadata')
    with pytest.raises(ValueError, match='overlapping'):
        InstallationStore(isolated).save([a, b])


@pytest.mark.parametrize('identifier', ['con', 'nul', 'com1', 'lpt9'])
def test_reserved_installation_ids_are_rejected(isolated, identifier):
    with pytest.raises(ValueError, match='directory name'):
        profile(isolated / 'root', identifier)


@pytest.mark.parametrize('destination', [
    r'C:\Saves.', r'C:\Saves ', r'C:\NUL\files', r'C:\saves:stream',
    r'C:relative', 'relative', '/tmp/\0saves', r'\\.\C:\saves',
    r'\\?\GLOBALROOT\Device\HarddiskVolume1\saves',
])
def test_invalid_destination_spellings_fail_before_writing(isolated, destination):
    entry = profile(isolated / 'a')
    with pytest.raises(ValueError):
        InstallationStore(isolated / 'inventory').save([replace(entry, saves=destination)])


def test_rom_and_configuration_destinations_cannot_be_deleted_as_saves(isolated):
    store = InstallationStore(paths.machine_dir())
    first, second = profile(isolated / 'a'), profile(isolated / 'b', 'second')
    for destination in (first.roms, str(paths.machine_dir() / 'installations' / first.id)):
        with pytest.raises(ValueError, match='overlap'):
            store.save([first, replace(second, saves=destination)])
    with pytest.raises(ValueError, match='overlapping'):
        store.save([replace(first, states=first.saves)])


def test_symlink_aliases_cannot_share_destinations(isolated):
    first, second = profile(isolated / 'a'), profile(isolated / 'b', 'second')
    target = Path(first.saves)
    target.mkdir()
    alias = isolated / 'alias'
    if os.name == 'nt':
        # Junctions work without the Windows developer-mode symlink privilege.
        result = subprocess.run(['cmd', '/c', 'mklink', '/J', str(alias), str(target)],
                                capture_output=True, timeout=30)
        assert result.returncode == 0, result.stderr
    else:
        alias.symlink_to(target, target_is_directory=True)
    try:
        with pytest.raises(ValueError, match='overlapping'):
            InstallationStore(isolated / 'inventory').save([first, replace(second, saves=str(alias))])
    finally:
        if os.name == 'nt':
            alias.rmdir()
        else:
            alias.unlink()


@pytest.mark.parametrize('data', [
    b'{"version":99,"profiles":[]}', b'[]', b'{"version":1}',
    b'{"version":1,"profiles":{}}', b'{"version":1,"profiles":[null]}',
])
def test_invalid_schema_is_not_silently_reset(isolated, data):
    store = InstallationStore(isolated / 'inventory')
    store.directory.mkdir()
    store.file.write_bytes(data)
    with pytest.raises(ValueError):
        store.load()
    with pytest.raises(ValueError):
        store.save([profile(isolated / 'a')])


def test_disconnected_and_unimplemented_runtime_never_fall_back(isolated, monkeypatch):
    entry = profile(isolated / 'a')
    select(entry)
    with pytest.raises(NotImplementedError, match='no legacy fallback'):
        RetroArchInterface()
    backend = LudoBackend()
    with pytest.raises(NotImplementedError, match='no legacy emulator fallback'):
        backend._start_sync()
    Path(entry.root).rmdir()
    with pytest.raises(FileNotFoundError, match='disconnected'):
        select(entry)
    with pytest.raises(FileNotFoundError, match='disconnected'):
        RetroArchInterface()
    with pytest.raises(FileNotFoundError, match='disconnected'):
        SettingsManager()
    assert not Path(entry.root).exists()


@pytest.mark.parametrize('identifier,frontend', [('retrobat', 'retrobat'), ('legacy', 'legacy')])
def test_disconnection_after_selection_blocks_account_and_runtime_operations(isolated, identifier, frontend):
    entry = profile(isolated / 'a', identifier, frontend)
    select(entry)
    Path(entry.root).rmdir()
    for operation in (SettingsManager, profiles.load, RetroArchInterface,
                      lambda: profiles.save_dirs('default'), LudoBackend()._start_sync):
        with pytest.raises(FileNotFoundError, match='disconnected'):
            operation()


async def test_new_installation_config_does_not_autodetect_legacy_frontend(isolated, monkeypatch):
    entry = profile(isolated / 'a')
    select(entry)
    def unexpected():
        pytest.fail('new installation probed the legacy frontend')
    monkeypatch.setattr('ludo_app.backend.detect_retrodeck', unexpected)
    result = await LudoBackend().get_config()
    assert result['rom_directory'] == entry.roms
    assert result['save_directory'] == str(profiles.save_dirs('default')['saves'])
    assert result['retrodeck_detected'] is False
    assert not SettingsManager().get('BIOS', 'custom_path', '')


def test_adapter_capability_gate_and_evidence(isolated):
    entry = profile(isolated / 'a')
    unknown = SimpleNamespace(capability=Capability())
    contracts = AdapterContracts(unknown, unknown, unknown)
    for operation in ('launch', 'saves', 'metadata'):
        with pytest.raises(NotImplementedError, match='not been validated'):
            contracts.require(entry, operation)
        assert capabilities(entry)[operation]['state'] == 'unknown'
    with pytest.raises(ValueError, match='needs evidence'):
        Capability('available')
    supported = SimpleNamespace(capability=Capability('available', 'automated', 'Fixture only'))
    assert AdapterContracts(supported, unknown, unknown).require(entry, 'launch') is supported


async def test_shared_rpc_registration_and_rollback(isolated):
    backend = LudoBackend()
    backend._settings = SettingsManager()
    assert (await backend.migrate_installation_settings())['active'] == 'legacy'
    entry = profile(isolated / 'RetroBat')
    assert (await backend.register_installation(vars(entry)))['success']
    with pytest.raises(ValueError, match='already registered'):
        await backend.register_installation(vars(entry))
    result = await backend.get_installations()
    assert [p['id'] for p in result['profiles']] == ['legacy', 'retrobat']
    assert all(p['connected'] for p in result['profiles'])
    assert result['profiles'][1]['capabilities']['launch']['evidence'] == 'none'
    assert (await backend.rollback_installation_settings())['success']
    assert [p['id'] for p in (await backend.get_installations())['profiles']] == ['legacy']


@pytest.mark.parametrize('selection', ['connected', 'unknown', 'disconnected'])
def test_desktop_binds_installation_before_backend_import(isolated, selection):
    entry = profile(isolated / 'RetroBat 東京')
    InstallationStore(paths.machine_dir()).save([entry])
    if selection == 'disconnected':
        Path(entry.root).rmdir()
    env = {**os.environ, 'PYTHONIOENCODING': 'utf-8',
           'LUDO_INSTALLATION': 'missing' if selection == 'unknown' else entry.id}
    env.pop('LUDO_PROFILE', None)
    server = Path(__file__).resolve().parents[2] / 'desktop' / 'backend' / 'server.py'
    script = (
        "import runpy, sys; runpy.run_path(sys.argv[1]); "
        "from romm_sync_engine import paths; "
        "print('selected=' + paths.installation().id); print(paths.config_dir())"
    )
    result = subprocess.run([sys.executable, '-c', script, str(server)],
                            env=env, capture_output=True, text=True,
                            encoding='utf-8', timeout=30)
    if selection == 'connected':
        assert result.returncode == 0, result.stderr
        assert 'selected=retrobat' in result.stdout
        assert str(entry.state_dir('default')) in result.stdout
    else:
        assert result.returncode != 0
        assert ('Unknown installation' if selection == 'unknown' else 'disconnected') in result.stderr


def test_desktop_reports_selected_adapter_startup_failure(isolated):
    entry = profile(isolated / 'RetroBat')
    InstallationStore(paths.machine_dir()).save([entry])
    env = {**os.environ, 'PYTHONIOENCODING': 'utf-8', 'LUDO_INSTALLATION': entry.id}
    env.pop('LUDO_PROFILE', None)
    server = Path(__file__).resolve().parents[2] / 'desktop' / 'backend' / 'server.py'
    script = """
import runpy, sys
engine = runpy.run_path(sys.argv[1])['Engine']()
try:
    engine.start(timeout=2)
except RuntimeError as error:
    assert isinstance(error.__cause__, NotImplementedError)
    assert 'no legacy emulator fallback' in str(error.__cause__)
    assert engine.loop.is_closed()
    print(error.__cause__)
else:
    raise AssertionError('An unimplemented adapter started successfully')
"""
    result = subprocess.run([sys.executable, '-c', script, str(server)], env=env,
                            capture_output=True, text=True, encoding='utf-8', timeout=10)
    assert result.returncode == 0, result.stderr
    assert entry.id in result.stdout
