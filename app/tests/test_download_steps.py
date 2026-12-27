"""What the Downloads page says a download is doing.

A game whose connection kept dropping went from 0 to 100% and back to 0 with no
word why. Each step, and each new attempt, now has its message, with the locale
key that lets the UI show it in its own language.

Run with:  pytest app/tests
"""
import asyncio
import threading
from types import SimpleNamespace

import pytest

from ludo_app.backend import LudoBackend, _ProgressTable
from romm_sync_engine.download_steps import EXTRACTING, step
from test_cancel_download import ROM, _settle, backend  # noqa: F401 (fixture)


@pytest.mark.parametrize('info, message, detail', [
    ({'progress': 0.4}, '', ''),
    ({'progress': 0.4, 'attempt': 2, 'attempts': 5}, 'Attempt 2/5', ''),
    ({'attempt': 2, 'attempts': 5, 'reconnecting': 'restart'},
     'Retrying (2/5)…', 'connection lost, starting over'),
    ({'attempt': 3, 'attempts': 5, 'reconnecting': 'resume'},
     'Retrying (3/5)…', 'connection lost, resuming'),
    ({'progress': 1.0, 'completed': True, 'attempt': 2, 'attempts': 5}, 'Finishing…', ''),
    ({'extracting': 30}, 'Extracting…', ''),
    ({'progress': 0.4, 'message': 'Downloading update…'}, 'Downloading update…', ''),
])
def test_step(info, message, detail):
    assert step(info) == (message, detail)


def test_entries_carry_the_locale_key():
    table = _ProgressTable()
    message, detail = step({'attempt': 2, 'attempts': 5, 'reconnecting': 'restart'})
    table[1] = {'state': 'downloading', 'message': message, 'detail': detail}
    assert table[1]['message_key'] == 'engine.download.retrying'
    assert table[1]['message_vars'] == {'attempt': 2, 'attempts': 5}
    assert table[1]['detail_key'] == 'engine.download.lostRestart'
    table[1] = {'state': 'extracting', 'message': EXTRACTING}
    assert table[1]['message_key'] == 'engine.download.extracting'
    table[1] = {'state': 'done', 'message': ''}
    assert 'message_key' not in table[1]


async def test_a_download_shows_its_steps(backend):  # noqa: F811
    seen = []

    class Table(_ProgressTable):
        def __setitem__(self, key, value):
            super().__setitem__(key, value)
            said = (self[key]['state'], str(self[key]['message']))
            if said not in seen:
                seen.append(said)
    backend._download_progress = Table()

    def download_rom(rom_id, name, dest, progress_callback=None, **_):
        for info in ({'progress': 0.5},
                     {'progress': 0.5, 'attempt': 2, 'attempts': 5, 'reconnecting': 'restart'},
                     {'progress': 0.1, 'attempt': 2, 'attempts': 5},
                     {'extracting': 30},
                     {'progress': 1.0, 'completed': True}):
            progress_callback(info)
        return False, 'stop here'
    backend._romm_client.download_rom = download_rom
    assert (await backend.download_game(ROM))['success']
    assert await _settle(backend) == 'error'
    await asyncio.sleep(0)
    assert seen == [('downloading', 'Preparing…'), ('downloading', ''),
                    ('downloading', 'Retrying (2/5)…'), ('downloading', 'Attempt 2/5'),
                    ('extracting', 'Extracting…'), ('downloading', 'Finishing…'),
                    ('error', 'stop here')]


def _sweep(tmp_path, download_rom):
    """Fetch the update of a Switch game that just arrived. (steps, installed)"""
    b = LudoBackend.__new__(LudoBackend)
    b._download_cancels, b._download_progress = set(), {}
    b._games_lock = threading.RLock()
    b._games_index, b._available_games = lambda: {}, []
    installed, said = [], []
    b._auto_sync = SimpleNamespace(
        switch_add_ons_for_rom=lambda *a, **k: [
            {'id': 2, 'fs_name': 'G [0100000000010800][v65536].nsp'}],
        switch_unresolved_siblings=lambda g: [],
        install_switch_add_on=lambda *a, **k: installed.append(a) or {'status': 'ok'})
    b._romm_client = SimpleNamespace(download_rom=lambda *a, **k: download_rom(b, *a, **k))
    b._sweep_switch_siblings(1, tmp_path / 'G.nsp', lambda info: said.append(
        tuple(map(str, step(info)))))
    return said, installed


def test_an_add_on_says_its_steps_too(tmp_path):
    def download_rom(b, rom_id, name, dest, progress_callback, **_):
        for info in ({'progress': 0.4},
                     {'progress': 0.4, 'attempt': 2, 'attempts': 5, 'reconnecting': 'restart'},
                     {'progress': 1.0, 'completed': True}):
            progress_callback(info)
        return True, 'ok'
    said, installed = _sweep(tmp_path, download_rom)
    assert said == [('Downloading update…', ''),
                    ('Retrying (2/5)…', 'connection lost, starting over'), ('Finishing…', '')]
    assert len(installed) == 1


def test_an_add_on_can_be_cancelled(tmp_path):
    def download_rom(b, rom_id, name, dest, progress_callback, cancellation_checker=None):
        assert not cancellation_checker()
        b._download_cancels.add(1)
        return (False, 'cancelled') if cancellation_checker() else (True, 'ok')
    assert _sweep(tmp_path, download_rom) == ([], [])


async def test_cancelling_the_base_game_of_an_update_is_a_cancel(backend, monkeypatch):  # noqa: F811
    """The entry's own file was the update: its base game was still coming."""
    backend._romm_client.download_rom = lambda *a, **k: (True, 'ok')
    backend._maybe_unzip_download = lambda dest, rid, slug=None: dest
    backend._maybe_decompress_switch = lambda p, rid: p
    backend._persist_snapshot_throttled = lambda: None
    backend._handle_switch_add_ons = lambda *a, **k: {
        'base': None, 'entry_file_installed': True, 'failures': [],
        'decompress_failures': [], 'cancelled': True}
    assert (await backend.download_game(ROM))['success']
    assert await _settle(backend) == 'cancelled'
    assert backend._activity == []
