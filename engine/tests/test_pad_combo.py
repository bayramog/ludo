"""Select + Start held, read from devices that are pipes here."""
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
A = 0x130


def press(pad, *codes, down=1):
    os.write(pad, b''.join(struct.pack('llHHi', 0, 0, 1, c, down) for c in codes))


def until(ok, seconds=3):
    end = time.time() + seconds
    while time.time() < end and not ok():
        time.sleep(0.01)
    return ok()


def watching(n=1, alive=lambda: True):
    """A watch over n pads; their writing ends, and the times it fired."""
    paths, pads, fired = [], [], []
    for i in range(n):
        path = TMP / f'pad{time.monotonic_ns()}-{i}'
        os.mkfifo(path)
        pads.append(os.open(path, os.O_RDWR))
        paths.append(str(path))
    w = P.ComboWatch(lambda: fired.append(time.monotonic()), alive, find=lambda: paths).start()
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
        press(pad, P.SELECT, P.START)
        time.sleep(0.6)
        assert len(fired) == 1
        press(pad, P.START, down=0), time.sleep(0.1), press(pad, P.START)
        assert until(lambda: len(fired) == 2)
    finally:
        P.HOLD = was
        done(w, [pad])


def test_not_for_a_tap_or_one_button_or_two_pads():
    w, pads, fired = watching(2)
    P.HOLD, was = 0.3, P.HOLD
    try:
        press(pads[0], P.SELECT, P.START), time.sleep(0.1), press(pads[0], P.SELECT, P.START, down=0)
        press(pads[0], P.SELECT, A), press(pads[1], P.START)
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


def test_only_devices_with_both_buttons():
    was, P._INPUT = P._INPUT, str(TMP / 'sys')
    size = struct.calcsize('l') * 8

    def device(name, *codes):
        bits = sum(1 << c for c in codes)
        words = []
        while bits:
            words.append(f'{bits & (1 << size) - 1:x}')
            bits >>= size
        folder = TMP / 'sys' / name / 'device/capabilities'
        folder.mkdir(parents=True)
        (folder / 'key').write_text(' '.join(reversed(words)) + '\n')
    try:
        device('event3', 1, 30, 200)
        device('event7', A, P.SELECT, P.START, 0x13c)
        device('event8', A, P.START)
        assert P.pads() == ['/dev/input/event7']
    finally:
        P._INPUT = was


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
