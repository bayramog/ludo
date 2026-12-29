"""Notice Select + Start held on any controller while a game has the screen.

For a shell inside Steam: the controller belongs to the game then, and Steam
tells its own pages nothing. The pad Steam makes for the game is an ordinary
input device though, and anyone may listen to it. The desktop shell reads its
pads itself (desktop/electron/ingame.cjs).
"""
import logging
import os
import select
import struct
import threading
import time

SELECT, START = 0x13a, 0x13b
HOLD = 0.9
RESCAN = 2.0
# How long a game may take to show up, and how often to look whether it's there.
GRACE = 90.0
LOOK = 4.0
_EVENT = struct.Struct('llHHi')
_INPUT = '/sys/class/input'


def _has_both(node):
    """Does this device have the two buttons? Its keys are a bit field, printed
    as hex words, the highest first."""
    try:
        with open(f'{_INPUT}/{node}/device/capabilities/key', encoding='ascii') as f:
            words = f.read().split()
    except OSError:
        return False
    size = struct.calcsize('l') * 8
    bits = 0
    for word in words:
        bits = bits << size | int(word, 16)
    return bool(bits >> SELECT & 1 and bits >> START & 1)


def pads():
    try:
        nodes = os.listdir(_INPUT)
    except OSError:
        return []
    return [f'/dev/input/{n}' for n in nodes if n.startswith('event') and _has_both(n)]


class ComboWatch:
    """Calls `on_hold` once per press-and-hold, from a thread of its own that
    ends by itself when `alive()` says the game is over."""

    def __init__(self, on_hold, alive, find=pads):
        self._on_hold, self._alive, self._find = on_hold, alive, find
        self._stop = threading.Event()
        self._fds = {}      # path → fd
        self._held = {}     # fd → which of the two
        self._due = None    # when the hold counts; False once it has
        self._thread = threading.Thread(target=self._run, daemon=True, name='ludo-pad-combo')

    def start(self):
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()

    def running(self):
        return self._thread.is_alive()

    def _run(self):
        rescan = 0.0
        look, last = 0.0, time.monotonic() + GRACE
        try:
            while not self._stop.is_set():
                now = time.monotonic()
                if now >= rescan:
                    self._open()
                    rescan = now + RESCAN
                if now >= look:
                    if self._alive():
                        # Twice gone, not once: a busy moment isn't the end.
                        last = now + 2 * LOOK
                    elif now > last:
                        return
                    look = time.monotonic() + LOOK
                wait = 0.5 if not self._due else min(0.5, max(0.0, self._due - now))
                self._read(wait)
                self._check()
        except Exception as e:
            logging.warning(f"[ingame] controllers no longer watched: {e}", exc_info=True)
        finally:
            for path in list(self._fds):
                self._close(path)

    def _open(self):
        found = self._find()
        for path in [p for p in self._fds if p not in found]:
            self._close(path)
        for path in found:
            if path in self._fds:
                continue
            try:
                self._fds[path] = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
            except OSError as e:
                logging.debug(f"[ingame] {path} not readable: {e}")

    def _close(self, path):
        fd = self._fds.pop(path)
        self._held.pop(fd, None)
        os.close(fd)

    def _read(self, wait):
        if not self._fds:
            self._stop.wait(wait)
            return
        ready, _, _ = select.select(list(self._fds.values()), [], [], wait)
        for path, fd in list(self._fds.items()):
            if fd not in ready:
                continue
            try:
                data = os.read(fd, _EVENT.size * 64)
            except BlockingIOError:
                continue
            except OSError:
                data = b''
            if not data:            # unplugged
                self._close(path)
                continue
            held = self._held.setdefault(fd, set())
            for *_, kind, code, value in _EVENT.iter_unpack(data[:len(data) // _EVENT.size * _EVENT.size]):
                if kind == 1 and code in (SELECT, START):
                    (held.add if value else held.discard)(code)

    def _check(self):
        if not any(len(h) == 2 for h in self._held.values()):
            self._due = None
        elif self._due is None:
            self._due = time.monotonic() + HOLD
        elif self._due and time.monotonic() >= self._due:
            self._due = False
            self._on_hold()
