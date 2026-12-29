"""Games downloaded with "Add games you download" on get a Steam shortcut.

The backend only queues them: the shell adds the shortcut, and says so.
"""
import asyncio

import pytest

from ludo_app import backend as B

S = B.steam_game_shortcuts


@pytest.fixture
def b(monkeypatch, tmp_path):
    b = B.LudoBackend.__new__(B.LudoBackend)
    settings, b.told = {}, []
    monkeypatch.setattr(B, 'load_decky_settings', lambda: dict(settings))
    monkeypatch.setattr(B, 'save_decky_settings', lambda s: (settings.clear(), settings.update(s)))
    monkeypatch.setattr(S, '_registry_path', lambda: tmp_path / 'reg.json')
    monkeypatch.setattr(S, 'desktop_shortcut_rom_ids', lambda: {5})
    monkeypatch.setattr(S, 'remove_game_shortcuts', lambda ids: {'removed': 0})
    monkeypatch.setattr(B._events, 'publish', b.told.append)
    b.games = {i: {'rom_id': i, 'is_downloaded': True} for i in (5, 7, 8)}
    b._games_index = lambda: b.games
    b._variant_parent_index = lambda: {70: 7}
    return b


run = asyncio.run


def test_off_unless_asked_for(b):
    assert run(b.get_steam_auto_add()) is False
    b._add_download_to_steam(7)
    assert run(b.get_pending_steam_adds()) == [] and not b.told


def test_a_download_waits_for_the_shell_until_it_is_added(b):
    assert run(b.set_steam_auto_add(True)) is True
    b._add_download_to_steam(8)
    b._add_download_to_steam(7)
    b._add_download_to_steam(7)
    assert run(b.get_pending_steam_adds()) == [8, 7] and b.told == ['game'] * 3
    run(b.finish_steam_add(8))
    assert run(b.get_pending_steam_adds()) == [7]


def test_another_version_adds_its_game(b):
    run(b.set_steam_auto_add(True))
    b._add_download_to_steam(70)
    b._add_download_to_steam(99)        # not a game Ludo lists
    assert run(b.get_pending_steam_adds()) == [7]


def test_one_already_in_steam_is_not_added_again(b):
    run(b.set_steam_auto_add(True))
    b._add_download_to_steam(5)
    assert not b.told
    b._add_download_to_steam(7)
    S.registry_set(7, 123)              # added by hand meanwhile
    assert run(b.get_pending_steam_adds()) == []


def test_deleted_or_switched_off_before_it_was_added(b):
    run(b.set_steam_auto_add(True))
    for rom in (7, 8):
        b._add_download_to_steam(rom)
    b._forget_steam_shortcuts([7])
    assert run(b.get_pending_steam_adds()) == [8]
    run(b.set_steam_auto_add(False))
    run(b.set_steam_auto_add(True))
    assert run(b.get_pending_steam_adds()) == [], 'only downloads from now on'
