"""#170: what a start from a game's own Steam shortcut must do first."""
from pathlib import Path
from unittest import mock

import pytest

from ludo_app.backend import LudoBackend
from ludo_app.host import HostProfile

DESKTOP = HostProfile("1.0.0", "-x86_64.AppImage", Path("/tmp/desk-rt"), "desktop")


def game(**kw):
    return dict({'rom_id': 7, 'name': 'Game', 'platform': 'DS', 'platform_slug': 'nds',
                 'file_name': 'Game.nds', 'is_downloaded': False}, **kw)


@pytest.fixture
def b(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    b = LudoBackend(host=DESKTOP)
    b._settings = mock.MagicMock()
    b._settings.get.side_effect = lambda s, k, d=None: str(tmp_path / 'roms') if k == 'rom_directory' else d
    b._romm_client = mock.MagicMock(authenticated=True)
    return b


def library(b, *games):
    b._available_games = list(games)
    b._games_index_cache = None


async def test_not_downloaded(b):
    library(b, game())
    r = await b.get_game_launch_info(7)
    assert (r['ready'], r['known'], r['downloaded'], r['connected']) == (True, True, False, True)
    assert r['game']['name'] == 'Game' and r['game']['is_downloaded'] is False


async def test_downloaded_works_offline_without_asking_romm(b):
    b._romm_client.authenticated = False
    library(b, game(is_downloaded=True, local_path='/x'))
    r = await b.get_game_launch_info(7)
    assert r['downloaded'] is True and r['connected'] is False
    b._romm_client.session.get.assert_not_called()


async def test_no_client_yet(b):
    b._romm_client = None
    library(b, game())
    assert (await b.get_game_launch_info(7))['connected'] is False


async def test_file_on_disk_the_list_missed(b, tmp_path):
    d = tmp_path / 'roms' / 'nds'
    d.mkdir(parents=True)
    (d / 'Game.nds').write_bytes(b'x' * 4096)
    library(b, game(no_server_file=True))
    r = await b.get_game_launch_info(7)
    assert r['downloaded'] is True and 'no_server_file' not in r['game']
    g = b._games_index()[7]             # the launch reads the list
    assert g['is_downloaded'] and g['local_path'] == str(d / 'Game.nds')


@pytest.mark.parametrize('state', ['downloading', 'extracting'])
@pytest.mark.parametrize('listed', [True, False])
async def test_half_unpacked_is_not_downloaded(b, tmp_path, state, listed):
    d = tmp_path / 'roms' / 'nds' / 'Game'
    d.mkdir(parents=True)
    (d / 'Game (Disc 1).chd').write_bytes(b'x' * 4096)
    library(b, game(file_name='Game', is_downloaded=listed, local_path=str(d)))
    b._download_progress = {7: {'state': state, 'percent': 20}}
    r = await b.get_game_launch_info(7)
    assert r['known'] and r['downloaded'] is False and r['game']['is_downloaded'] is False
    b._download_progress = {7: {'state': 'done'}}
    assert (await b.get_game_launch_info(7))['downloaded'] is True


async def test_library_not_loaded_is_not_the_same_as_unknown(b):
    library(b)
    assert (await b.get_game_launch_info(7))['ready'] is False
    library(b, game(rom_id=8))
    r = await b.get_game_launch_info(7)
    assert r['ready'] is True and r['known'] is False


async def test_version_folded_into_another_game(b, tmp_path):
    parent = game(rom_id=9, name='Main', _region_variant_ids=[7],
                  sibling_roms=[{'id': 7, 'name': 'V'}],
                  _sibling_files=[{'id': 7, 'fs_name': 'V.nds', 'has_file_on_disk': False}])
    library(b, parent)
    r = await b.get_game_launch_info(7)
    assert r['known'] and not r['downloaded'] and r['game']['rom_id'] == 7
    assert r['game']['no_server_file'] is True and 'sibling_roms' not in r['game']
    f = tmp_path / 'V.nds'
    f.write_bytes(b'x' * 4096)
    parent['_variant_downloads'] = {'7': {'local_path': str(f), 'file_name': 'V.nds'}}
    r = await b.get_game_launch_info(7)
    assert r['downloaded'] is True and r['game']['is_downloaded'] is True


async def test_folded_version_on_disk_the_list_missed(b, tmp_path):
    d = tmp_path / 'roms' / 'nds'
    d.mkdir(parents=True)
    (d / 'V.nds').write_bytes(b'x' * 4096)
    library(b, game(rom_id=9, name='Main', _region_variant_ids=[7],
                    sibling_roms=[{'id': 7, 'name': 'V'}],
                    _sibling_files=[{'id': 7, 'name': 'V', 'fs_name': 'V.nds'}]))
    assert (await b.get_game_launch_info(7))['downloaded'] is True
    v = b._variant_game(b._games_index(), 7, 7)
    assert v and v['local_path'] == str(d / 'V.nds')
