"""The shared backend exposes discovery, not a shell-specific auto-configuration."""

import importlib.util
from pathlib import Path

import pytest

from ludo_app.backend import LudoBackend
from romm_sync_engine import paths

_fixture_path = Path(__file__).parents[2] / 'engine' / 'tests' / 'emudeck_fixture.py'
_spec = importlib.util.spec_from_file_location('emudeck_fixture', _fixture_path)
_fixture = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_fixture)


@pytest.fixture
def installation(tmp_path):
    return _fixture.managed(tmp_path)


async def test_preview_deduplicates_and_exposes_fresh_revision(installation):
    state, frontend, _, _ = installation
    backend = LudoBackend()
    before = await backend.preview_emudeck_installations(str(state), [str(frontend)])
    assert before['success'] and len(before['installations']) == 1
    state.write_text(state.read_text(encoding='utf-8') + '\n# manager update\n', encoding='utf-8')
    after = await backend.preview_emudeck_installations(
        str(state), previous_revision=before['revision'])
    assert after['success'] and after['changed']
    assert after['read_only'] and after['requires_confirmation']


async def test_preview_does_not_touch_profile_settings_or_restart_sync(
        installation, monkeypatch, tmp_path):
    state, _, _, _ = installation
    monkeypatch.setattr(paths, '_profile', 'default')
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.setenv('USERPROFILE', str(tmp_path))
    monkeypatch.setenv('APPDATA', str(tmp_path / 'AppData' / 'Roaming'))
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path / 'AppData' / 'Local'))
    backend = LudoBackend()
    def unexpected(*args, **kwargs):
        pytest.fail('discovery must not persist or restart sync')
    monkeypatch.setattr(backend, '_stop_sync', unexpected)
    monkeypatch.setattr(backend, '_start_sync', unexpected)
    config = paths.config_dir() / 'settings.ini'
    before = config.read_bytes() if config.exists() else None
    assert (await backend.preview_emudeck_installations(str(state)))['success']
    assert (config.read_bytes() if config.exists() else None) == before


async def test_two_installation_previews_do_not_share_results(installation, tmp_path):
    state, _, _, _ = installation
    other_state, _, _, other_library = _fixture.managed(tmp_path / 'Other account')
    backend = LudoBackend()
    first = await backend.preview_emudeck_installations(str(state))
    other = await backend.preview_emudeck_installations(str(other_state))
    assert first['installations'][0]['id'] != other['installations'][0]['id']
    assert other['installations'][0]['roots']['roms'] == str(other_library / 'roms')
    assert await backend.preview_emudeck_installations(str(state)) == first


@pytest.mark.parametrize('arguments', [
    {'standalone_roots': 'not a list'},
    {'standalone_roots': [None]},
    {'settings_path': 123},
    {'settings_path': ''},
    {'previous_revision': 123},
    {'settings_path': 'bad\x00path'},
    {'standalone_roots': ['bad\x00path']},
    {'settings_path': 'bad\ud800path'},
])
async def test_invalid_rpc_input_returns_an_explicit_error(arguments):
    result = await LudoBackend().preview_emudeck_installations(**arguments)
    assert not result['success'] and result['error'] and result['read_only']


async def test_missing_or_reset_manager_state_never_returns_old_paths(installation):
    state, _, _, _ = installation
    backend = LudoBackend()
    assert (await backend.preview_emudeck_installations(str(state)))['success']
    state.unlink()
    result = await backend.preview_emudeck_installations(str(state))
    assert not result['success'] and 'installations' not in result


async def test_sharing_violation_returns_an_error_without_stale_installations(
        installation, monkeypatch):
    from romm_sync_engine import frontend_installations
    state, _, _, _ = installation
    backend = LudoBackend()
    before = await backend.preview_emudeck_installations(str(state))
    assert before['success']
    def locked(*args, **kwargs):
        raise PermissionError(13, 'sharing violation', str(state))
    monkeypatch.setattr(frontend_installations.os, 'open', locked)
    result = await backend.preview_emudeck_installations(str(state),
                                                       previous_revision=before['revision'])
    assert not result['success'] and 'sharing violation' in result['error']
    assert 'installations' not in result and 'revision' not in result
