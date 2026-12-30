"""The menu's buttons held, read from devices that are pipes here."""
import os
import struct
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from romm_sync_engine import pad_combo as P  # noqa: E402

TMP = Path(tempfile.mkdtemp())
A, L3, R3 = (P.CODES[n] for n in ('a', 'l3', 'r3'))


def press(pad, *codes, down=1):
    os.write(pad, b''.join(struct.pack('llHHi', 0, 0, 1, c, down) for c in codes))


def until(ok, seconds=3):
    end = time.time() + seconds
    while time.time() < end and not ok():
        time.sleep(0.01)
    return ok()


def watching(n=1, alive=lambda: True, buttons=P.DEFAULT):
    """A watch over n pads; their writing ends, and the times it fired."""
    paths, pads, fired = [], [], []
    for i in range(n):
        path = TMP / f'pad{time.monotonic_ns()}-{i}'
        os.mkfifo(path)
        pads.append(os.open(path, os.O_RDWR))
        paths.append(str(path))
    w = P.ComboWatch(lambda: fired.append(time.monotonic()), alive, buttons, find=lambda names: paths).start()
    assert until(lambda: len(w._fds) == n)
    return w, pads, fired


def done(w, pads):
    w.stop()
    assert until(lambda: not w.running())
    for p in pads:
        os.close(p)


def test_fires_once_per_hold():
    w, (pad,), fired = watching()
    P.HOLD, was = 0.2, P.HOLD
    try:
        press(pad, L3, R3)
        time.sleep(0.6)
        assert len(fired) == 1
        press(pad, R3, down=0), time.sleep(0.1), press(pad, R3)
        assert until(lambda: len(fired) == 2)
    finally:
        P.HOLD = was
        done(w, [pad])


def test_not_for_a_tap_or_one_button_or_two_pads():
    w, pads, fired = watching(2)
    P.HOLD, was = 0.3, P.HOLD
    try:
        press(pads[0], L3, R3), time.sleep(0.1), press(pads[0], L3, R3, down=0)
        press(pads[0], L3, A), press(pads[1], R3)
        time.sleep(0.6)
        assert not fired
    finally:
        P.HOLD = was
        done(w, pads)


def test_ends_with_the_game():
    was = P.GRACE, P.LOOK
    P.GRACE, P.LOOK = 0.3, 0.1
    playing = threading.Event()
    playing.set()
    w, pads, _ = watching(alive=playing.is_set)
    try:
        time.sleep(0.8)
        assert w.running()
        playing.clear()
        assert until(lambda: not w.running())
        assert not w._fds
    finally:
        P.GRACE, P.LOOK = was
        done(w, pads)


def test_ones_own_buttons_with_a_trigger_that_is_an_axis():
    w, (pad,), fired = watching(buttons=['select', 'r2'])
    P.HOLD, was = 0.1, P.HOLD

    def pull(value):
        os.write(pad, struct.pack('llHHi', 0, 0, 3, P.Z_RZ['r2'], value))
    try:
        press(pad, L3, R3, P.CODES['select']), pull(20), time.sleep(0.4)
        assert not fired                        # a finger resting on it
        pull(200)
        assert until(lambda: len(fired) == 1)
        pull(0), time.sleep(0.05), pull(255)
        assert until(lambda: len(fired) == 2)
    finally:
        P.HOLD = was
        done(w, [pad])


def test_it_loads_where_there_is_no_fcntl():
    import subprocess
    subprocess.run([sys.executable, '-c',
                    'import sys; sys.modules["fcntl"] = None; from romm_sync_engine import pad_combo'],
                   check=True, cwd=Path(__file__).resolve().parents[1])


def test_what_can_be_a_combination():
    assert P.valid(['select', 'r1']) == ['select', 'r1']
    assert P.valid(('a', 'b', 'l2')) == ['a', 'b', 'l2']
    assert P.valid(['l1', 'r1', 'select', 'start'])
    for no in (None, True, False, [], ['l3'], ['l3', 'l3'], ['l3', 'home'], ['a', 'b', 'x', 'y', 'l1'], 'l3', [1, 2], [['a'], 'b']):
        assert P.valid(no) is None, no


def test_only_devices_with_all_the_buttons():
    was, P._INPUT = P._INPUT, str(TMP / 'sys')
    size = struct.calcsize('l') * 8

    def device(name, *codes, kind='key'):
        bits = sum(1 << c for c in codes)
        words = []
        while bits:
            words.append(f'{bits & (1 << size) - 1:x}')
            bits >>= size
        folder = TMP / 'sys' / name / 'device/capabilities'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / kind).write_text(' '.join(reversed(words)) + '\n')
    try:
        device('event3', 1, 30, 200)
        device('event7', A, L3, R3, 0x13c)
        device('event8', A, R3)
        device('event7', 0, 1, 3, 4, 5, kind='abs')
        device('event9', L3, R3)                # not a pad
        assert P.pads() == ['/dev/input/event7']
        assert P.pads(['r3', 'r2']) == ['/dev/input/event7']
        assert P.pads(['r3', 'l2']) == []
        # An Xbox pad on Bluetooth: Z and RZ are its right stick.
        device('event5', 0, 1, 2, 5, 9, 10, 16, 17, kind='abs')
        assert P.triggers('event5') == {'l2': 10, 'r2': 9}
        device('event6', 0, 1, 2, 5, 16, 17, kind='abs')
        assert P.triggers('event6') == {}
    finally:
        P._INPUT = was


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
