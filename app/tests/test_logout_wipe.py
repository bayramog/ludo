"""Log out with "delete downloads and saves", in a throwaway folder.

Emulators' own saves go too (what exactly: engine/tests/test_save_wipe.py), and
while an emulator is open nothing is deleted and the account stays signed in.
"""
import asyncio
import types

import pytest

from ludo_app import backend as B
from romm_sync_engine import save_wipe
from romm_sync_engine.sync_core import SettingsManager


@pytest.fixture
def ludo(tmp_path, monkeypatch):
    monkeypatch.setattr(B, 'CONFIG_DIR', tmp_path)
    monkeypatch.setattr(B, 'load_decky_settings', dict)
    monkeypatch.setattr(B, 'save_decky_settings', lambda ds: None)
    monkeypatch.setattr(B, '_record_activity', lambda *a: None)
    b = B.LudoBackend.__new__(B.LudoBackend)
    b._games_lock = B.threading.RLock()
    rom, save = tmp_path / 'A.iso', tmp_path / 'saves/A[1].srm'
    save.parent.mkdir()
    b.kept = [save.with_name(n) for n in ('A1.srm.backup', 'A[1].srm.txt', 'B.srm.backup')]
    b.gone = [rom, save, save.with_name('A[1].srm.backup'),
              save.with_name('A[1].srm.local-20261227-101010')]
    for f in b.gone + b.kept:
        f.write_bytes(b'x')
    # Two other versions of it, one a folder.
    versions = {'2': {'local_path': str(tmp_path / 'B.iso')},
                '3': {'local_path': str(tmp_path / 'C')}, '1': {'local_path': str(rom)}}
    (tmp_path / 'C').mkdir()
    for f in (tmp_path / 'B.iso', tmp_path / 'C/disc.bin'):
        f.write_bytes(b'x')
        b.gone.append(f)
    b.gone.append(tmp_path / 'C')
    b._available_games = [{'rom_id': 1, 'is_downloaded': True, 'local_path': str(rom),
                           '_variant_downloads': versions}]
    b._retroarch = types.SimpleNamespace(
        bios_manager=None, get_save_files=lambda: {'saves': [{'path': str(save)}], 'states': []})
    b._auto_sync, b._romm_client = object(), None
    b.steps = []
    b._stop_sync = lambda: b.steps.append('stop')
    b._rpc_state_lock = B.threading.RLock()
    b._clear_library_cache = b._invalidate_account_user_cache = lambda: None
    monkeypatch.setattr(save_wipe, 'busy', lambda sync: '')

    def wipe(sync):
        # The game's file says which save is its own, so it must still be here.
        b.steps.append(('wipe', sync is b.manager, rom.exists()))
        return 2, ['PS2 (Odd.ps2)']
    monkeypatch.setattr(save_wipe, 'wipe', wipe)
    b.manager = b._auto_sync
    settings = SettingsManager()
    settings.set('RomM', 'client_token', 'rmm_test')
    return b


def token():
    return SettingsManager().get('RomM', 'client_token', '')


def test_everything_goes_and_what_stayed_is_named(ludo):
    result = asyncio.run(ludo.logout(wipe_data=True))
    assert result['success'], result
    assert (result['deleted_roms'], result['deleted_saves']) == (3, 3)
    assert result['kept_saves'] == ['PS2 (Odd.ps2)']
    assert ludo.steps == ['stop', ('wipe', True, True)]
    assert [f for f in ludo.gone if f.exists()] == []
    assert all(f.exists() for f in ludo.kept)
    assert '_variant_downloads' not in ludo._available_games[0]
    assert token() == ''


def test_an_open_emulator_stops_it_before_anything_is_touched(ludo, monkeypatch):
    monkeypatch.setattr(save_wipe, 'busy', lambda sync: 'RPCS3')
    result = asyncio.run(ludo.logout(wipe_data=True))
    assert result['success'] is False
    assert result['error'] == 'Close RPCS3 first.'
    assert result['error_key'] == 'engine.logout.closeEmulator'
    assert result['error_vars'] == {'emulator': 'RPCS3'}
    assert ludo.steps == []
    assert all(f.exists() for f in ludo.gone)
    assert ludo._available_games[0]['is_downloaded']
    assert token() == 'rmm_test'


def test_before_sync_ever_started(ludo, monkeypatch):
    ludo._auto_sync, ludo.manager = None, object()
    monkeypatch.setattr(ludo, '_new_auto_sync', lambda: ludo.manager, raising=False)
    assert asyncio.run(ludo.logout(wipe_data=True))['success']
    assert ludo.steps == ['stop', ('wipe', True, True)]


def test_keeping_the_files_ignores_an_open_emulator(ludo, monkeypatch):
    monkeypatch.setattr(save_wipe, 'busy', lambda sync: 'RPCS3')
    assert asyncio.run(ludo.logout())['success']
    assert ludo.steps == ['stop']
    assert all(f.exists() for f in ludo.gone)
    assert token() == ''
