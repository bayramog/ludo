"""Mid-reconnect is not offline: the snapshot stays browseable.

Finish/restart clears the RomM client and _connection_attempted. Treating that
window like a dropped network hid every not-yet-downloaded game behind
"No games in this group." — the symptom on the Xbox Ally after Ready to go
stuck on Connecting.

Run with:  pytest app/tests/test_reconnect_library_browse.py
"""
import asyncio
import threading
from types import SimpleNamespace

from ludo_app.backend import LudoBackend


class _Probe(LudoBackend):
    """Avoid LudoBackend.__init__ and the class-level reachability latch."""

    def __init__(self, *, client=None, online=None, attempted=False, games=None):
        self._games_lock = threading.Lock()
        self._romm_client = client
        self._probe_online = online
        self._connection_attempted = attempted
        self._available_games = games or []
        self._platform_slug_to_name = {}

    @property
    def _online(self):
        return self._probe_online

    def _disabled_platforms(self):
        return set()

    def _screenshot_mode(self):
        return False


def test_reconnect_window_is_not_offline():
    assert _Probe(client=None, online=None, attempted=False)._is_offline() is False
    assert _Probe(client=None, online=True, attempted=False)._is_offline() is False


def test_known_unreachable_server_is_offline():
    assert _Probe(client=None, online=False, attempted=True)._is_offline() is True


def test_failed_auth_after_attempt_is_offline():
    assert _Probe(client=None, online=True, attempted=True)._is_offline() is True
    assert _Probe(client=SimpleNamespace(authenticated=False),
                  online=True, attempted=True)._is_offline() is True
    assert _Probe(client=SimpleNamespace(authenticated=True),
                  online=True, attempted=True)._is_offline() is False


def test_platform_games_include_undownloaded_during_reconnect():
    games = [
        {'rom_id': 1, 'name': 'Zelda', 'platform': 'Game Boy',
         'is_downloaded': False, 'has_cover': False},
        {'rom_id': 2, 'name': 'Mario', 'platform': 'Game Boy',
         'is_downloaded': True, 'has_cover': False},
        {'rom_id': 3, 'name': 'Sonic', 'platform': 'Genesis',
         'is_downloaded': False, 'has_cover': False},
    ]
    b = _Probe(client=None, online=None, attempted=False, games=games)
    result = asyncio.run(LudoBackend.get_library_games(b, 'platform', 'Game Boy'))
    assert result['success'] is True
    assert [g['name'] for g in result['games']] == ['Mario', 'Zelda']


def test_unreachable_server_keeps_only_downloaded_games():
    games = [
        {'rom_id': 1, 'name': 'Zelda', 'platform': 'Game Boy',
         'is_downloaded': False, 'has_cover': False},
        {'rom_id': 2, 'name': 'Mario', 'platform': 'Game Boy',
         'is_downloaded': True, 'has_cover': False},
    ]
    b = _Probe(client=None, online=False, attempted=True, games=games)
    result = asyncio.run(LudoBackend.get_library_games(b, 'platform', 'Game Boy'))
    assert result['success'] is True
    assert [g['name'] for g in result['games']] == ['Mario']
