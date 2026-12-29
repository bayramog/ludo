"""The in-game menu's bookkeeping around a launch."""
import threading
import time
from types import SimpleNamespace

import pytest

from ludo_app.ingame_menu import InGameMenu

GAME = {'rom_id': 40, 'name': 'Home Alone'}


def make(tmp_path, on=True):
    asked = []
    ra = SimpleNamespace(ingame_menu=on, ingame_session=lambda *a: asked.append(a) or 'session')
    return InGameMenu(SimpleNamespace(_retroarch=ra, _auto_sync=None), tmp_path), asked


def test_a_failed_launch_leaves_the_game_before_it(tmp_path):
    m, _ = make(tmp_path)
    m.launched(GAME, '/a.sfc', 'snes9x', 'SNES')
    first = m._current()
    undo = m.launched({'rom_id': 41, 'name': 'Other'}, '/b.sfc', 'snes9x', 'SNES')
    assert m._session is None and m._game['rom_id'] == 41
    undo()
    assert m._session is first and m._game['rom_id'] == 40


def test_the_session_waits_until_it_is_needed(tmp_path):
    m, asked = make(tmp_path)
    m.launched(GAME, '/a.sfc', 'snes9x', 'SNES')
    assert not asked
    assert m._current() == 'session' == m._current()
    assert len(asked) == 1


@pytest.mark.asyncio
async def test_no_menu_where_the_host_has_none(tmp_path):
    m, asked = make(tmp_path, on=False)
    m.launched(GAME, '/a.sfc', 'snes9x', 'SNES')()
    assert (await m.open())['success'] is False
    assert (await m.running()) == {'running': False}
    assert not asked


def test_save_and_exit_is_continued_once(tmp_path):
    m, _ = make(tmp_path)
    m._set_resume(40, True)
    again, _ = make(tmp_path)          # after a restart of Ludo
    assert again.take_resume(41) is False
    assert again.take_resume(40) is True
    assert again.take_resume(40) is False


def test_the_launch_before_is_forgotten_until_the_new_one_is_there(tmp_path):
    m, _ = make(tmp_path)
    ra = m._plugin._retroarch
    ra.launched_emulator = ('eden', 5)
    undo = m.launched(GAME, '/a.nsp', '', 'Nintendo Switch')
    assert ra.launched_emulator is None
    undo()
    assert ra.launched_emulator == ('eden', 5)


def test_a_game_steam_starts_is_listened_to(tmp_path, monkeypatch):
    from romm_sync_engine import events, pad_combo
    made, told = [], []

    class Watch:
        def __init__(self, hold, alive):
            self.hold, self.alive, self.up = hold, alive, False
            made.append(self)

        def start(self):
            self.up = True
            return self

        def stop(self):
            self.up = False
    monkeypatch.setattr(pad_combo, 'ComboWatch', Watch)
    monkeypatch.setattr(events, 'publish', told.append)
    m, _ = make(tmp_path)
    ra = m._plugin._retroarch
    ra.emulator_process_running = lambda: True
    ra.ingame_session = lambda *a: SimpleNamespace(keeper=False)
    m.launched(GAME, '/a.sfc', 'snes9x', 'SNES')
    m.steam_starts('')
    assert ra.launched_emulator == ('', None) and made[0].up and made[0].alive()
    made[0].hold()
    assert told == ['ingame']
    assert m._current().keeper is True      # nobody else would un-pause it
    m.launched(GAME, '/b.sfc', 'snes9x', 'SNES')
    m.steam_starts('eden')
    assert not made[0].up and made[1].up
    m.stop()
    assert not made[1].up


def test_no_listening_without_a_menu(tmp_path):
    m, _ = make(tmp_path, on=False)
    m.launched(GAME, '/a.sfc', 'snes9x', 'SNES')
    m.steam_starts('')
    assert m._combo is None and m._plugin._retroarch.launched_emulator is None


def test_a_launch_continues_once_the_emulator_answers(tmp_path):
    m, _ = make(tmp_path)
    answers = [False, False, True]
    asked = threading.Event()

    def load():
        got = answers.pop(0)
        if not answers:
            asked.set()
        return got
    m._plugin._retroarch.ingame_session = lambda *a: SimpleNamespace(load_newest=load)
    m.launched(GAME, '/a.iso', '', 'PS2')
    m._plugin._retroarch.launched_emulator = ('pcsx2', 5)
    m.continue_there()
    assert asked.wait(5)
    assert not [t for t in threading.enumerate() if t.name == 'ludo-menu-continue' and t.join(2)]


def test_the_next_launch_ends_the_wait(tmp_path):
    m, _ = make(tmp_path)
    m._plugin._retroarch.ingame_session = lambda *a: SimpleNamespace(load_newest=lambda: False)
    m.launched(GAME, '/a.iso', '', 'PS2')
    m._plugin._retroarch.launched_emulator = ('pcsx2', 5)
    m.continue_there()
    m.launched({'rom_id': 41, 'name': 'Other'}, '/b.iso', '', 'PS2')
    end = time.time() + 5
    while time.time() < end and any(t.name == 'ludo-menu-continue' for t in threading.enumerate()):
        time.sleep(0.02)
    assert not any(t.name == 'ludo-menu-continue' for t in threading.enumerate())


@pytest.mark.asyncio
async def test_states_of_an_emulator_of_its_own_are_not_uploaded(tmp_path):
    m, _ = make(tmp_path)
    sent = []
    m._plugin._auto_sync = SimpleNamespace(
        upload_enabled=True, process_save_upload=lambda p: sent.append(p),
        _record_synced=lambda p: sent.append(p), _save_upload_fingerprints=lambda: None)
    made = tmp_path / 'x.p2s'
    made.write_bytes(b'x')
    s = SimpleNamespace(synced=False, save=lambda: made, load=lambda n: True, quit=lambda: True,
                        states=lambda: [{'before_loading': True, 'path': str(made)}])
    m._plugin._retroarch.ingame_session = lambda *a: s
    m.launched(GAME, '/a.iso', '', 'PS2')
    assert (await m.save())['success'] and (await m.load(1))['success']
    assert (await m.exit(True)) == {'success': True, 'saved': True}
    time.sleep(0.1)
    assert sent == [] and m.take_resume(40) is True


def test_retroarch_was_told_at_launch_where_to_continue(tmp_path):
    """And its session isn't made early: its folders may not be known yet."""
    m, asked = make(tmp_path)
    m.launched(GAME, '/a.sfc', 'snes9x', 'SNES')
    m._plugin._retroarch.launched_emulator = ('', 5)
    m.continue_there()
    for t in threading.enumerate():
        if t.name == 'ludo-menu-continue':
            t.join(2)
    assert not asked and not any(t.name == 'ludo-menu-continue' for t in threading.enumerate())
