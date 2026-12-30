"""PCSX2's states in the in-game menu (ingame_pcsx2), against a stand-in that
answers as PCSX2 v2.9.269 does: OK before, and even without, doing anything."""
import os
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from romm_sync_engine import ingame_pcsx2, pcsx2_standalone  # noqa: E402

GAME = 'SLES-50217 (2277CAEB)'
NOW = 0x9A5E0000


def state(path, fmt=NOW, version='v2.9.269', where=b''):
    tmp = path.with_name(path.name + '.part')
    with zipfile.ZipFile(tmp, 'w') as z:
        z.writestr('PCSX2 Savestate Version.id', struct.pack('<I', fmt) + version.encode() + b'\0' * 24)
        z.writestr('eeMemory.bin', where)
        z.writestr('Screenshot.png', b'picture of ' + where)
    os.replace(tmp, path)


class Fake:
    def __init__(self, tmp):
        self.states, self.at, self.loaded, self.saves = tmp / 'sstates', b'start', [], True
        self.states.mkdir()
        self.serial = 'SLES-50217'
        self.path = str(tmp / 'pcsx2.sock')
        self.srv = socket.socket(socket.AF_UNIX)
        self.srv.bind(self.path)
        self.srv.listen()
        threading.Thread(target=self.run, daemon=True).start()

    def file(self, n):
        return self.states / f'{GAME}.{n:02d}.p2s'

    def run(self):
        while True:
            c, _ = self.srv.accept()
            with c:
                got = c.recv(100)
                op, arg = got[4], got[5:]
                out = b''
                if op in (0x8, 0xC, 0xD):
                    text = {0x8: 'PCSX2 v2.9.269', 0xC: self.serial, 0xD: '2277caeb'}[op].encode() + b'\0'
                    out = struct.pack('<I', len(text)) + text
                c.sendall(struct.pack('<I', 5 + len(out)) + b'\0' + out)
            if op == 0x9 and self.saves:
                time.sleep(0.05)
                state(self.file(arg[0]), where=self.at)
            if op == 0xA:
                self.loaded.append(arg[0])
                self.at = zipfile.ZipFile(self.file(arg[0])).read('eeMemory.bin')


class Game(ingame_pcsx2.Pcsx2):
    def pids(self):
        return [os.getpid()]

    def _sockets(self, pid):
        return [self.fake.path]

    # The process is this test: it is only noted whether it would stand still.
    def freeze(self):
        self._guard = self._guard or 'held'
        return True

    def thaw(self):
        self._seen()
        self._guard = None


def game(tmp, **kw):
    fake = Fake(tmp)
    s = Game(None, [], fake.states, tmp / 'notes.json', **kw)
    s.fake = fake
    return s, fake


def test_save_takes_a_free_slot(tmp):
    s, fake = game(tmp)
    state(fake.file(1), where=b'the player own')
    assert not s.can_save, 'nothing is known of the game yet'
    assert s.status() == 'PLAYING' and s.can_save
    s.freeze()
    made = s.save()
    assert made == fake.file(2) and s._guard, 'the game stands still again'
    assert zipfile.ZipFile(fake.file(1)).read('eeMemory.bin') == b'the player own'
    got = s.states()
    assert [x['slot'] for x in got] == [2, 1] and got[0]['here'] and not got[1]['here']
    assert s.read_picture(got[0]['picture']) == b'picture of start'


def test_full_slots_are_never_overwritten(tmp):
    s, fake = game(tmp)
    for n in range(1, 11):
        state(fake.file(n), where=b'the player own')
    assert s.save() == fake.file(11)
    for n in range(1, 11):
        assert zipfile.ZipFile(fake.file(n)).read('eeMemory.bin') == b'the player own'


def test_own_saves_make_room(tmp):
    s, fake = game(tmp)
    for _ in range(12):
        assert s.save()
    assert len(s.states()) == 10 and s._used_numbers() == set(range(1, 11))


def test_load_and_back(tmp):
    s, fake = game(tmp)
    s.save()
    fake.at = b'later'
    s.freeze()
    assert s.load(1) and s._guard
    time.sleep(0.05)
    assert fake.at == b'start'
    before = next(x for x in s.states() if x['before_loading'])
    assert before['slot'] == 90
    assert s.load(90)
    time.sleep(0.05)
    assert fake.at == b'later'
    assert sorted(x['slot'] for x in s.states()) == [1, 90], 'no copy stays behind'


def test_a_state_of_another_version(tmp):
    s, fake = game(tmp)
    state(fake.file(3), fmt=0x9A5D0000, version='v2.9.80', where=b'old')
    assert not s.status() == '' and not s.states()[0]['other_core'], 'not known yet'
    assert s.load(3) is False and fake.loaded == [] and fake.at == b'start'
    assert next(x for x in s.states() if x['slot'] == 3)['other_core']


def test_not_loaded_when_the_position_cant_be_kept(tmp):
    s, fake = game(tmp)
    s.save()
    fake.saves = False
    limit, ingame_pcsx2.SAVE_TIMEOUT = ingame_pcsx2.SAVE_TIMEOUT, 0.3
    try:
        assert s.save() is None
        assert s.load(1) is False and fake.loaded == []
    finally:
        ingame_pcsx2.SAVE_TIMEOUT = limit


def test_continue(tmp):
    s, fake = game(tmp)
    fake.serial = ''
    assert s.load_newest() is False, 'the game has not started'
    fake.serial = 'SLES-50217'
    assert s.load_newest() is True and fake.loaded == [], 'nothing to continue'
    s.save()
    fake.at = b'later'
    s.load(1)
    fake.loaded.clear()
    assert s.load_newest() is True
    time.sleep(0.05)
    assert fake.loaded == [1], 'not the position before loading'


def test_continue_not_behind_the_memory_card(tmp):
    card = tmp / 'game.ps2'
    card.write_bytes(b'x')
    s, fake = game(tmp, card=card)
    s.save()
    os.utime(card, (time.time() + 3600,) * 2)
    assert s.load_newest() is True and fake.loaded == []


def test_hardcore_has_no_states(tmp):
    (tmp / 'inis').mkdir()
    ini = tmp / 'inis' / 'PCSX2.ini'
    for text, loads in (('', True), ('[Achievements]\nEnabled = true\nChallengeMode = false\n', True),
                        ('[Achievements]\nEnabled = true\nChallengeMode = true\n', False),
                        ('[Achievements]\nEnabled = false\nChallengeMode = true\n', True)):
        ini.write_text(text)
        assert pcsx2_standalone.loads_states(tmp) is loads, text
    s, _ = game(tmp, loads=False)
    assert s.status() == 'PLAYING' and not s.can_save and s.load_newest() is True


def test_remote_control_for_this_run_only(tmp):
    own = tmp / 'own.ini'
    own.write_text('[EmuCore]\nEnablePINE = false\nEnableCheats = true\n\n[Patches]\nEnable = a\nEnable = b\n')
    for remote in (False, True):
        text = pcsx2_standalone.write_game_config(
            tmp / 'g.ini', tmp / 'c.ps2', tmp, base_settings=own, remote=remote).read_text()
        assert ('EnablePINE = true' in text) is remote
        assert ('EnablePINE = false' in text) is not remote
        assert text.count('[EmuCore]') == 1 and 'Enable = a\nEnable = b' in text and 'EnableCheats = true' in text
    assert 'EnablePINE = false' in own.read_text()


def test_where_it_listens(tmp):
    """In its own XDG_RUNTIME_DIR, as this process sees that folder."""
    (tmp / 'pcsx2.sock').touch()
    p = subprocess.Popen([sys.executable, '-c', 'input()'], stdin=subprocess.PIPE,
                         env={**os.environ, 'XDG_RUNTIME_DIR': str(tmp)})
    try:
        end = time.time() + 5
        while time.time() < end and not (got := ingame_pcsx2.Pcsx2._sockets(p.pid)):
            time.sleep(0.02)
        assert [os.path.samefile(g, tmp / 'pcsx2.sock') for g in got] == [True], got
    finally:
        p.communicate(b'\n')


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            with tempfile.TemporaryDirectory() as d:
                fn(Path(d))
            print('ok', name)
