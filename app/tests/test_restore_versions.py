"""Version restore preserves card ownership and effective installation roots."""
import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from ludo_app.backend import LudoBackend
from romm_sync_engine.sync_core import AutoSyncManager, RetroArchInterface


def backend(tmp_path, entry, platform='psx'):
    game = {'rom_id': 1, 'platform_slug': platform,
            'local_path': str(tmp_path / 'Game.chd')}
    Path(game['local_path']).write_bytes(b'content')
    ra = RetroArchInterface.__new__(RetroArchInterface)
    ra.save_dirs = {'saves': tmp_path, 'states': tmp_path}
    ra.get_save_files = lambda: {}
    ra.emulator_process_running = lambda: False
    auto = AutoSyncManager.__new__(AutoSyncManager)
    auto.retroarch = ra
    auto.get_games = lambda: [game]
    auto._core_for_game = lambda game: 'pcsx_rearmed'
    auto.is_packed_save_op = lambda op: False
    auto._download_dir = lambda *args, **kwargs: tmp_path
    b = LudoBackend.__new__(LudoBackend)
    b._retroarch, b._auto_sync, b._settings = ra, auto, None
    b._romm_client = SimpleNamespace(
        authenticated=True, get_save_history=lambda rid: ([entry], [entry]))
    return b, auto


@pytest.mark.parametrize('downloaded', [b'MC' + b'b' * (128 * 1024 - 2), b'malformed card'])
def test_rpc_refuses_unrelated_raw_ps1_card(tmp_path, downloaded):
    entry = {'id': 7, 'file_name': 'autosave.srm', 'slot': 'autosave'}
    b, _ = backend(tmp_path, entry)
    dest = tmp_path / 'Game.srm'
    old = b'MC' + b'a' * (128 * 1024 - 2)
    dest.write_bytes(old)

    def download(sid, kind, staged, **kwargs):
        Path(staged).write_bytes(downloaded)
        return True

    b._romm_client.download_save_by_id = download
    result = asyncio.run(b.restore_save_version(1, 7, 'saves'))
    assert not result['success']
    assert 'game-aware sync' in result['message']
    assert dest.read_bytes() == old


def test_rpc_reports_invalid_effective_root_without_guessing(tmp_path):
    entry = {'id': 7, 'file_name': 'Game.state'}
    b, auto = backend(tmp_path, entry)

    def invalid(*args, **kwargs):
        raise ValueError('configured directory is a file')

    auto._download_dir = invalid
    result = asyncio.run(b.restore_save_version(1, 7, 'states'))
    assert not result['success']
    assert 'configured directory is a file' in result['message']
    assert [p.name for p in tmp_path.iterdir()] == ['Game.chd']


@pytest.mark.parametrize('suffix, slot', [('.state42', 'slot42'), ('.state.auto', 'auto')])
def test_rpc_restores_foreign_state_under_local_content_name(tmp_path, suffix, slot):
    entry = {'id': 7, 'file_name': 'Foreign [2026-11-28_01-00-00]' + suffix, 'slot': slot}
    b, _ = backend(tmp_path, entry)

    def download(sid, kind, staged, **kwargs):
        Path(staged).write_bytes(b'state')
        return True

    b._romm_client.download_save_by_id = download
    b._romm_client.fetch_screenshot_bytes = lambda *args: None
    result = asyncio.run(b.restore_save_version(1, 7, 'states'))
    assert result['success']
    assert (tmp_path / ('Game' + suffix)).read_bytes() == b'state'
    assert not list(tmp_path.glob('Foreign*'))
