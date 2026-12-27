"""A game's shortcut joins the Steam collection of its platform (#170).

Library entries keep the platform's name under `platform`; asking them for
`platform_name` left every shortcut without a collection, in both shells.
"""
import asyncio

import pytest

from ludo_app import backend as B


@pytest.mark.parametrize('game, want', [
    ({'platform': 'Game Boy', 'platform_slug': 'gb'}, 'Game Boy'),
    ({'platform': 'Unknown', 'platform_slug': 'gb'}, 'Nintendo Game Boy'),
    ({'platform': 'Unknown'}, ''),
])
def test_both_shells_get_the_platform(monkeypatch, game, want):
    b = B.LudoBackend.__new__(B.LudoBackend)
    b._platform_slug_to_name = {'gb': 'Nintendo Game Boy'}
    b._games_index = lambda: {7: {'rom_id': 7, 'name': 'Battle Bull', **game}}
    b._game_cover_file = lambda rom_id: None
    sent = {}
    monkeypatch.setattr(B.steam_game_shortcuts, 'add_game_shortcut',
                        lambda *a, **kw: sent.update(kw) or {'success': True})

    deck = asyncio.run(b.get_game_steam_art(7))
    asyncio.run(b.set_game_steam_shortcut(7, True, exe='/opt/ludo'))

    assert deck['platform_name'] == want
    assert sent['platform_name'] == want
