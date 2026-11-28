"""Shared installation contracts; no frontend/emulator support is inferred."""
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


def test_coexisting_installations_and_accounts_do_not_share_settings_or_saves(isolated, monkeypatch):
    entries = [profile(isolated / 'RetroBat'),
               profile(isolated / 'ES-DE', 'standalone', 'es-de', 'user'),
               profile(isolated / 'EmuDeck', 'managed', 'es-de', 'emudeck')]
    store = InstallationStore(paths.machine_dir())
    store.save(entries)
    managers, destinations, registries = [], [], []
    for entry in store.load():
        monkeypatch.setattr(paths, '_profile_locked', False)
        select(entry)
        manager = SettingsManager()
        manager.set('Emulators', 'selected_core', entry.id)
        manager.set('Game', 'same-name.rom', entry.id)
        managers.append(manager)
        own = profiles.save_dirs('default')
        assert own != profiles.save_dirs('second-account')
        for kind in ('saves', 'states'):
            target = own[kind] / 'same-name.sav'
            target.parent.mkdir(parents=True)
            target.write_text(entry.id)
            destinations.append(target)
        assert manager.get('Download', 'rom_directory') == entry.roms
        assert manager.get('Download', 'save_directory') == str(own['saves'])
        registries.append(profiles._file())
    assert len(set(registries)) == 3
    assert len({m.config_file for m in managers}) == 3
    for manager, entry in zip(managers, entries):
        manager.load_settings()
        assert manager.get('Game', 'same-name.rom') == entry.id
    assert [p.read_text() for p in destinations] == ['retrobat'] * 2 + ['standalone'] * 2 + ['managed'] * 2
    with pytest.raises(RuntimeError, match='before resolving'):
        select(entries[0])


def test_legacy_migration_and_rollback_preserve_literal_paths_and_bytes(isolated):
    settings = SettingsManager()
    settings.set('Download', 'rom_directory', str(isolated / 'ROM 東京 %50'))
    settings.set('Download', 'save_directory', str(isolated / 'Existing saves'))
    settings.set('RetroArch', 'savestate_directory', str(isolated / 'Existing states'))
    before = settings.config_file.read_bytes()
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


@pytest.mark.parametrize('target', ['installations.json', 'installations.rollback.json'])
def test_failed_write_keeps_inventory_and_recovers(isolated, monkeypatch, target):
    store = InstallationStore(isolated)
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
    assert not list(isolated.glob('.installations-*'))
    monkeypatch.setattr(os, 'replace', original)
    store.save([first, second])
    store.rollback()
    assert store.load() == [first]


def test_inventory_contention_never_writes(isolated):
    store = InstallationStore(isolated)
    entry = profile(isolated / 'a')
    store.save([entry])
    before = store.file.read_bytes()
    lock = ProcessLock(isolated / 'installations.lock')
    assert lock.acquire()
    try:
        with pytest.raises(RuntimeError, match='another process'):
            store.register(profile(isolated / 'b', 'second'))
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


def test_invalid_schema_is_not_silently_reset(isolated):
    store = InstallationStore(isolated)
    store.file.write_text('{"version":99,"profiles":[]}')
    with pytest.raises(ValueError, match='schema'):
        store.load()
    with pytest.raises(ValueError, match='schema'):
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
