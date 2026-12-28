"""The in-game menu's bookkeeping around a launch."""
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
