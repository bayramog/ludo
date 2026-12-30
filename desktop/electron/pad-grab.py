"""Hold the controllers for the in-game menu, so its presses never reach the
game behind it. Run as: python -I -c <this> <retroarch port> <event node>...

Exclusive use of a pad (EVIOCGRAB) silences it for every other reader, Ludo's
own included, so each event read here is passed on to stdout as a uint32 node
index and the 24-byte input_event. "release" on stdin lets go.

stdin closing without that word means Ludo is gone: the game it paused would
sit there paused for good, so it is told to carry on.
"""
import fcntl
import os
import select
import socket
import struct
import sys
import time

EVIOCGRAB = 0x40044590
EVIOCGKEY = (2 << 30) | (96 << 16) | (0x45 << 8) | 0x18
EVENT = 24


def keys_down(fd):
    try:
        return any(fcntl.ioctl(fd, EVIOCGKEY, bytes(96)))
    except OSError:
        return False


def wait_released(fds, seconds):
    """Grab or let go only between presses: whoever loses the pad mid-press
    never hears the release, and keeps the button down."""
    end = time.monotonic() + seconds
    while time.monotonic() < end and any(keys_down(fd) for fd in fds):
        time.sleep(0.01)


def carry_on(port):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(1)
        for _ in range(5):
            s.sendto(b"GET_STATUS", ("127.0.0.1", port))
            if b" PAUSED " not in s.recv(4096):
                return
            s.sendto(b"PAUSE_TOGGLE", ("127.0.0.1", port))
            time.sleep(0.2)
    except OSError:
        pass


def main():
    port, nodes = int(sys.argv[1]), sys.argv[2:]
    fds = {}
    for i, node in enumerate(nodes):
        try:
            fds[os.open(node, os.O_RDONLY | os.O_NONBLOCK)] = i
        except OSError:
            pass
    wait_released(fds, 5)
    for fd in fds:
        try:
            while os.read(fd, EVENT * 64):
                pass                       # what came before the grab was read
        except OSError:
            pass
        try:
            fcntl.ioctl(fd, EVIOCGRAB, 1)
        except OSError:
            pass
    out = sys.stdout.buffer
    out.write(struct.pack("I", 0xFFFFFFFF) + bytes(EVENT))   # holding them now
    out.flush()
    asked = False
    while True:
        try:
            ready, _, _ = select.select([0, *fds], [], [])
            if 0 in ready:
                asked = b"release" in os.read(0, 64)
                break
            for fd in ready:
                try:
                    data = os.read(fd, EVENT * 64)
                except OSError:
                    data = b""
                if not data:
                    fds.pop(fd)            # unplugged
                    continue
                for o in range(0, len(data) - EVENT + 1, EVENT):
                    out.write(struct.pack("I", fds[fd]) + data[o:o + EVENT])
            out.flush()
        except (BrokenPipeError, OSError):
            break
    wait_released(fds, 2)
    for fd in fds:
        os.close(fd)
    if not asked:
        carry_on(port)


main()
