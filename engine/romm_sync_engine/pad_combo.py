"""Notice the menu's buttons held on any controller while a game has the screen.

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

# Name → key code, as Steam's pad and the Xbox ones have them. The desktop shell
# has the same names (desktop/electron/ingame.cjs).
CODES = {'a': 0x130, 'b': 0x131, 'x': 0x133, 'y': 0x134, 'l1': 0x136, 'r1': 0x137,
         'l2': 0x138, 'r2': 0x139, 'select': 0x13a, 'start': 0x13b,
         'l3': 0x13d, 'r3': 0x13e}
# Triggers are an axis on most pads, a key on some. Which axis: triggers().
Z_RZ = {'l2': 0x02, 'r2': 0x05}
BRAKE_GAS = {'l2': 0x0a, 'r2': 0x09}
RX = 0x03
PULLED = 0.3
DEFAULT = ('l3', 'r3')


def valid(names):
    """`names` as a combination, or None when it can't be one."""
    if not isinstance(names, (list, tuple)):
        return None
    known = {n for n in names if isinstance(n, str) and n in CODES}
    return list(names) if len(known) == len(names) and 2 <= len(names) <= 3 else None


HOLD = 0.35
RESCAN = 2.0
# How long a game may take to show up, and how often to look whether it's there.
GRACE = 90.0
LOOK = 4.0
_EVENT = struct.Struct('llHHi')
_INPUT = '/sys/class/input'


def _bits(node, kind):
    """What a device has, of one kind: a bit field printed as hex words, the
    highest first."""
    try:
        with open(f'{_INPUT}/{node}/device/capabilities/{kind}', encoding='ascii') as f:
            words = f.read().split()
    except OSError:
        return 0
    size = struct.calcsize('l') * 8
    bits = 0
    for word in words:
        bits = bits << size | int(word, 16)
    return bits


def triggers(node):
    """Name → axis of a pad's triggers. Where it has GAS and BRAKE, or no RX,
    its Z and RZ are the right stick (an Xbox pad on Bluetooth). The desktop
    shell has the same rule (desktop/electron/native-input.cjs)."""
    axes = _bits(node, 'abs')
    if any(axes >> a & 1 for a in BRAKE_GAS.values()):
        found = BRAKE_GAS
    elif axes and not axes >> RX & 1:
        found = {}
    else:
        found = Z_RZ
    return {n: a for n, a in found.items() if not axes or axes >> a & 1}


def _has(node, names):
    keys = _bits(node, 'key')
    # Any pad has this one. A keyboard has none of them, a mouse has others.
    if not keys >> CODES['a'] & 1:
        return False
    axes = triggers(node) if _bits(node, 'abs') else {}
    return all(keys >> CODES[n] & 1 or n in axes for n in names)


def pads(names=DEFAULT):
    """The devices that have all of these buttons."""
    try:
        nodes = os.listdir(_INPUT)
    except OSError:
        return []
    return [f'/dev/input/{n}' for n in nodes if n.startswith('event') and _has(n, names)]


def _axis_top(fd, axis):
    """How far an axis goes, asked of the kernel (EVIOCGABS)."""
    import fcntl        # not on Windows, where this module is still imported
    try:
        info = fcntl.ioctl(fd, 2 << 30 | 24 << 16 | 0x45 << 8 | 0x40 + axis, bytes(24))
        return struct.unpack('<6i', info)[2] or 255
    except OSError:
        return 255


class ComboWatch:
    """Calls `on_hold` once per press-and-hold, from a thread of its own that
    ends by itself when `alive()` says the game is over."""

    def __init__(self, on_hold, alive, buttons=DEFAULT, find=pads):
        self._on_hold, self._alive, self._find = on_hold, alive, find
        self._buttons = tuple(buttons)
        self._keys = {CODES[n]: n for n in buttons}
        self._axes = {}     # fd → axis → name, of its triggers among them
        self._tops = {}     # (fd, axis) → how far it goes
        self._stop = threading.Event()
        self._fds = {}      # path → fd
        self._held = {}     # fd → which of them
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
        found = self._find(self._buttons)
        for path in [p for p in self._fds if p not in found]:
            self._close(path)
        for path in found:
            if path in self._fds:
                continue
            try:
                fd = self._fds[path] = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
                self._axes[fd] = {a: n for n, a in triggers(os.path.basename(path)).items()
                                  if n in self._buttons}
            except OSError as e:
                logging.debug(f"[ingame] {path} not readable: {e}")

    def _close(self, path):
        fd = self._fds.pop(path)
        self._held.pop(fd, None)
        self._axes.pop(fd, None)
        for key in [k for k in self._tops if k[0] == fd]:
            del self._tops[key]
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
                if kind == 1 and code in self._keys:
                    name, down = self._keys[code], bool(value)
                elif kind == 3 and code in self._axes[fd]:
                    if (fd, code) not in self._tops:
                        self._tops[fd, code] = _axis_top(fd, code)
                    name, down = self._axes[fd][code], value > PULLED * self._tops[fd, code]
                else:
                    continue
                (held.add if down else held.discard)(name)

    def _check(self):
        if not any(len(h) == len(self._buttons) for h in self._held.values()):
            self._due = None
        elif self._due is None:
            self._due = time.monotonic() + HOLD
        elif self._due and time.monotonic() >= self._due:
            self._due = False
            self._on_hold()
