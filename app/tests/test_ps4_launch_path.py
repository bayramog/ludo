"""Play on a downloaded PS4 game: its eboot.bin, or why it can't start."""
import asyncio
import json
from pathlib import Path
from unittest import mock

import pytest

from ludo_app import backend as backend_module
from ludo_app.backend import LudoBackend
from ludo_app.host import HostProfile
from romm_sync_engine import shadps4


@pytest.fixture
def backend(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(backend_module, 'CONFIG_DIR', tmp_path / 'config')
    b = LudoBackend(host=HostProfile("1.0.0", "-x86_64.AppImage", Path("/tmp/desk-rt"), "desktop"))
    b._retroarch = mock.MagicMock()
    b._retroarch._gamescope_running.return_value = True
    b._ready_to_boot = mock.AsyncMock(side_effect=lambda g, path: (path, None))
    b._core_gap = lambda *a: {}
    b._bios_gap = lambda *a: None
    b._pre_launch_sync = mock.AsyncMock(return_value=None)
    return b


def have(backend, folder, *names):
    for name in names:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(b'x')
    backend._games_index = lambda: {7: {
        'rom_id': 7, 'name': 'G', 'is_downloaded': True, 'platform_slug': 'ps4',
        'platform': 'PlayStation 4', 'local_path': str(folder)}}


def test_the_eboot_starts_and_there_is_nothing_to_pick(backend, tmp_path):
    have(backend, tmp_path / 'G', 'CUSA00265/eboot.bin', 'CUSA00265/data/a.iso', 'a.m3u')
    assert backend._resolve_launch_path(str(tmp_path / 'G'), None, 'ps4') == str(
        tmp_path / 'G/CUSA00265/eboot.bin')
    assert asyncio.run(backend.get_local_discs(7))['discs'] == []


def test_a_pkg_says_what_is_missing(backend, tmp_path):
    have(backend, tmp_path / 'G', 'G.pkg')
    backend._retroarch.build_launch_command.return_value = (None, shadps4.PKG_MESSAGE)
    backend._retroarch.launch_game.return_value = (False, shadps4.PKG_MESSAGE)
    for launch in (backend.prepare_steam_launch, backend.launch_game):
        r = asyncio.run(launch(7))
        assert not r['success']
        assert (r['message'], r['message_key']) == (
            str(shadps4.PKG_MESSAGE), 'engine.ps4NeedsUnpacked')


@pytest.mark.parametrize('app, quiet', [(shadps4.APP_ID, True), ('org.libretro.RetroArch', None)])
def test_gaming_mode_keeps_shadps4_out_of_the_log(backend, tmp_path, app, quiet):
    have(backend, tmp_path / 'G', 'eboot.bin')
    backend._retroarch.build_launch_command.return_value = (['flatpak', 'run', app], None)
    r = asyncio.run(backend.prepare_steam_launch(7))
    assert r['success'], r
    spec = json.loads((tmp_path / 'config/session/launch-spec.json').read_text())
    assert spec.get('quiet') is quiet
