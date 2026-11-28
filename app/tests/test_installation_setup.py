"""Setup inventories paths without configuring or launching a frontend."""
import os

import pytest

from ludo_app import installation_setup
from ludo_app.backend import LudoBackend
from ludo_app.host import HostProfile
from romm_sync_engine import paths
from romm_sync_engine.sync_core import SettingsManager


def make_installation(root):
    (root / 'emulationstation').mkdir(parents=True)
    (root / 'emulationstation' / 'emulationstation.exe').write_bytes(b'fixture')
    (root / 'emulatorLauncher.exe').write_bytes(b'fixture')
    for name in ('roms', 'saves', 'bios'):
        (root / name).mkdir()
    (root / 'emulationstation' / 'es_settings.cfg').write_bytes(b'user edits')
    return root


@pytest.fixture
def backend(monkeypatch, tmp_path):
    for key in ('HOME', 'USERPROFILE', 'LOCALAPPDATA', 'APPDATA'):
        monkeypatch.setenv(key, str(tmp_path / 'home'))
    monkeypatch.setattr(paths, '_profile', 'default')
    b = LudoBackend(host=HostProfile('test', '-test', tmp_path / 'runtime'))
    b._settings = SettingsManager()
    return b


def snapshot(root):
    return {str(path.relative_to(root)): path.read_bytes()
            for path in root.rglob('*') if path.is_file()}


async def test_multiple_portable_roots_read_only_and_unverified(backend, tmp_path):
    first = make_installation(tmp_path / 'RetroBat 東京 %50')
    second = make_installation(tmp_path / 'Other drive' / 'RetroBat')
    before = snapshot(tmp_path)
    reply = await backend.get_installation_setup([str(first), str(second), str(first / '.')])
    assert reply['success']
    assert len(reply['profiles']) == 2
    assert snapshot(tmp_path) == before
    for profile in reply['profiles']:
        assert profile['availability'] == 'available'
        assert set(profile['capabilities'].values()) == {'unverified'}
        assert 'Native games' in profile['scope']
        assert 'Does not activate' in profile['effect']
        assert all(entry['exists'] for entry in profile['paths'].values())


async def test_partial_missing_and_retry(backend, tmp_path):
    root = tmp_path / 'RetroBat'
    root.mkdir()
    missing = tmp_path / 'Disconnected drive' / 'RetroBat'
    reply = await backend.get_installation_setup([str(root), str(missing)])
    assert [p['availability'] for p in reply['profiles']] == ['partial', 'missing']
    before = backend._settings.config_file.read_bytes()
    assert not (await backend.select_installation_setup(str(root)))['success']
    assert backend._settings.config_file.read_bytes() == before
    make_installation(root)
    assert (await backend.get_installation_setup([str(root)]))['profiles'][0]['availability'] == 'available'
    assert (await backend.select_installation_setup(str(root)))['success']


async def test_selection_is_literal_persistent_and_frontend_stays_unchanged(backend, tmp_path):
    root = make_installation(tmp_path / 'Portable 東京 %50')
    before = snapshot(root)
    legacy_roms = backend._settings.get('Download', 'rom_directory')
    backup = backend._settings.config_file.read_bytes()
    reply = await backend.select_installation_setup(str(root))
    assert reply == {'success': True, 'selected_root': str(root)}
    backend._settings.load_settings()
    assert (await backend.get_installation_setup())['selected_root'] == str(root)
    assert backend._settings.get('Download', 'rom_directory') == legacy_roms
    assert snapshot(root) == before
    # Rolling back this additive preference requires no frontend migration.
    backend._settings.config_file.write_bytes(backup)
    backend._settings.config.clear()
    backend._settings.load_settings()
    assert (await backend.get_installation_setup())['selected_root'] == ''
    assert snapshot(root) == before


@pytest.mark.parametrize('existing_selection', [False, True])
async def test_failed_selection_replace_keeps_disk_and_shared_parser(backend, tmp_path, monkeypatch, existing_selection):
    first = make_installation(tmp_path / 'First')
    second = make_installation(tmp_path / 'Second')
    if existing_selection:
        assert (await backend.select_installation_setup(str(first)))['success']
    before = backend._settings.config_file.read_bytes()
    replace = os.replace
    def fail_replace(source, target):
        if target == backend._settings.config_file:
            raise PermissionError('settings destination busy')
        return replace(source, target)
    with monkeypatch.context() as patch:
        patch.setattr(os, 'replace', fail_replace)
        failed = await backend.select_installation_setup(str(second))
        assert not failed['success'] and 'busy' in failed['message']
    assert backend._settings.config_file.read_bytes() == before
    expected = str(first) if existing_selection else ''
    assert (await backend.get_installation_setup())['selected_root'] == expected
    assert not list(backend._settings.config_dir.glob('settings-*.tmp'))
    assert (await backend.select_installation_setup(str(second)))['success']


@pytest.mark.parametrize('roots', [['relative'], [None], 'not a list', [''] * 33])
async def test_invalid_discovery_is_reported_without_writes(backend, roots):
    before = backend._settings.config_file.read_bytes()
    reply = await backend.get_installation_setup(roots)
    assert not reply['success'] and reply['message']
    assert backend._settings.config_file.read_bytes() == before


def test_windows_conventional_location_is_bounded_and_missing_is_visible(tmp_path, monkeypatch):
    default = tmp_path / 'C drive' / 'RetroBat'
    monkeypatch.setattr(installation_setup, 'WINDOWS_DEFAULT_ROOT', str(default))
    reply = installation_setup.installation_setup([], '', windows=True)
    assert reply['enabled'] and len(reply['profiles']) == 1
    assert reply['profiles'][0]['availability'] == 'missing'
    assert not default.exists()
    make_installation(default)
    reply = installation_setup.installation_setup([str(default)], '', windows=True)
    assert len(reply['profiles']) == 1 and reply['profiles'][0]['availability'] == 'available'
    assert not installation_setup.installation_setup([], '', windows=False)['enabled']


async def test_preview_before_sync_initialization_reads_preference_without_writes(backend, tmp_path):
    root = make_installation(tmp_path / 'Cold start')
    assert (await backend.select_installation_setup(str(root)))['success']
    backend._settings = None
    before = snapshot(tmp_path)
    reply = await backend.get_installation_setup()
    assert reply['success'] and reply['selected_root'] == str(root)
    assert snapshot(tmp_path) == before
    assert backend._settings is None
    config_file = paths.config_dir() / 'settings.ini'
    config_file.write_text('private malformed setting line\n', encoding='utf-8')
    before = snapshot(tmp_path)
    failed = await backend.get_installation_setup()
    assert not failed['success'] and 'Restore a valid settings backup' in failed['message']
    assert 'private malformed' not in failed['message']
    assert snapshot(tmp_path) == before


async def test_selection_before_sync_initialization_uses_shared_settings_contract(backend, tmp_path):
    root = make_installation(tmp_path / 'Cold start')
    backend._settings = None
    assert (await backend.select_installation_setup(str(root)))['success']
    assert backend._settings.get('InstallationSetup', 'selected_root') == str(root)
