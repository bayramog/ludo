"""The in-game menu over an emulator of its own, against stand-ins, programs
with names no real emulator has, so that nothing else on the machine, another
test included, takes them for one."""
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

import psutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from romm_sync_engine import ingame_standalone as S  # noqa: E402

TMP = Path(tempfile.mkdtemp())
KINDS = {'ludofake-a': 'fake-a', 'ludofake-b': 'fake-b'}
W = S.proc_watch
_classify = W.classify_comm
W.classify_comm = lambda comm: KINDS.get(comm.strip()) or _classify(comm)
S.QUIT_SIGNAL['fake-b'] = signal.SIGINT
# Waits without a child process: bash puts off a SIGINT while one runs.
IDLE = "exec {f}<>%s/fifo; while :; do read -t 0.05 -u $f; done" % TMP
os.mkfifo(TMP / 'fifo')


def start(kind, script=IDLE, pass_fds=()):
    name = next(n for n, k in KINDS.items() if k == kind)
    path = TMP / name
    path.write_text(f'#!/bin/bash\n{script}\n')
    path.chmod(0o755)
    # From a background job it would be born deaf to SIGINT.
    proc = subprocess.Popen(
        [str(path)], pass_fds=pass_fds, preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
    end = time.time() + 5
    while time.time() < end and not S.processes(kind, proc.pid, S.start_time(proc.pid)):
        time.sleep(0.02)
    return proc


def deaf():
    """An emulator that won't quit when told, and by now is."""
    ready = TMP / 'deaf'
    ready.unlink(missing_ok=True)
    p = start('fake-a', f"trap '' TERM; touch {ready}; {IDLE}")
    assert until(ready.exists)
    threading.Thread(target=p.wait, daemon=True).start()
    return p


def state(proc):
    return Path(f'/proc/{proc.pid}/stat').read_text().rsplit(')', 1)[1].split()[0]


def until(ok, seconds=5):
    end = time.time() + seconds
    while time.time() < end:
        if ok():
            return True
        time.sleep(0.02)
    return False


def test_stopped_while_the_menu_is_up():
    p = start('fake-a')
    s = S.Standalone('fake-a', p.pid)
    try:
        assert s.status() == 'PLAYING' and s.answers()
        assert s.freeze() and state(p) == 'T' and s.status() == 'PAUSED'
        guard = s._guard
        assert s.freeze() and s._guard is guard     # not let go in between
        assert s.pause()
        s.resume()
        assert state(p) != 'T' and s.status() == 'PLAYING' and not s.pause()
    finally:
        p.kill(), p.wait()
    assert s.status() == '' and not s.answers()


def test_goes_on_by_itself_when_ludo_is_gone():
    p = start('fake-a')
    ludo = subprocess.Popen(
        [sys.executable, '-c', f'''
import sys, time
sys.path.insert(0, {str(Path(S.__file__).parents[1])!r})
from romm_sync_engine import ingame_standalone as S
W = S.proc_watch; old = W.classify_comm
W.classify_comm = lambda c: 'fake-a' if c == 'ludofake-a' else old(c)
s = S.Standalone('fake-a', {p.pid}); s.freeze(); s.pause(); print('held', flush=True); time.sleep(60)
'''], stdout=subprocess.PIPE)
    try:
        assert ludo.stdout.readline() == b'held\n' and state(p) == 'T'
        ludo.kill()
        assert until(lambda: state(p) != 'T')
    finally:
        ludo.kill(), ludo.wait(), p.kill(), p.wait()


def test_goes_on_when_no_menu_shows_up():
    p, was = start('fake-a'), S.UNSEEN_LIMIT
    try:
        S.UNSEEN_LIMIT = 0.3
        s = S.Standalone('fake-a', p.pid)
        assert s.freeze() and until(lambda: state(p) != 'T') and not s.pause()
        assert s.freeze() and s.pause()
        time.sleep(0.6)
        assert state(p) == 'T'
        s.resume()
    finally:
        S.UNSEEN_LIMIT = was
        p.kill(), p.wait()


def test_an_online_game_is_not_stopped():
    p, was = start('fake-a'), S.online
    try:
        S.online = lambda pids, web: True
        s = S.Standalone('fake-a', p.pid)
        assert not s.freeze() and state(p) != 'T' and not s.pause()
    finally:
        S.online = was
        p.kill(), p.wait()


def test_what_counts_as_online():
    def conn(ip, port, status='ESTABLISHED'):
        return types.SimpleNamespace(raddr=(ip, port), status=status)
    real = psutil.Process
    try:
        for conns, everyone, no_web in (
                ([], False, False),
                ([conn('127.0.0.1', 9999), conn('::1', 443)], False, False),
                ([conn('140.82.121.5', 443)], True, False),
                ([conn('140.82.121.5', 443), conn('8.8.8.8', 30000)], True, True),
                ([conn('8.8.8.8', 30000, 'TIME_WAIT')], False, False)):
            psutil.Process = lambda pid: types.SimpleNamespace(net_connections=lambda kind: conns)
            assert (S.online([1]), S.online([1], web=False)) == (everyone, no_web), conns
    finally:
        psutil.Process = real
    assert 'vita3k' in S.WEB_IS_NOT_PLAY        # looks at GitHub at every start


def test_a_game_that_gets_mail_is_let_go():
    port = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    port.bind(('127.0.0.1', 0))
    p = start('fake-a', pass_fds=[port.fileno()])
    try:
        s = S.Standalone('fake-a', p.pid)
        assert s.freeze() and s.pause()             # a silent socket is no match
        out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        out.sendto(b'hello', port.getsockname())
        time.sleep(0.05)
        assert not s.pause() and state(p) != 'T'
    finally:
        p.kill(), p.wait(), port.close()


def test_only_the_one_ludo_started():
    old = start('fake-b')
    time.sleep(0.05)
    new = start('fake-b')
    try:
        assert S.Standalone('fake-b', new.pid).pids() == [new.pid]
        assert S.Standalone('fake-b', old.pid).pids() == [old.pid]
    finally:
        for p in (old, new):
            p.kill(), p.wait()


def test_an_appimage_is_its_emulator_not_its_helper():
    """As PCSX2's: the emulator is called AppRun, the helper after the file."""
    # Not a copy of sleep: where coreutils are one program, it goes by its name.
    bash, exes = shutil.which('bash'), {}
    for name in ('ludofake-a', 'ludofake-a.AppImage'):
        exes[name] = TMP / 'apps' / name
        exes[name].parent.mkdir(exist_ok=True)
        shutil.copy(bash, exes[name])
    real = subprocess.Popen([str(exes['ludofake-a']), '-c', IDLE])
    helper = subprocess.Popen([str(exes['ludofake-a.AppImage']), '-c', IDLE])
    was = W._read_stat
    try:
        assert until(lambda: 'ludofake' in W.read_exe(real.pid))
        # What a program calls itself, prctl(PR_SET_NAME), can't be set from here.
        names = {real.pid: 'AppRun', helper.pid: 'ludofake-a'}
        W._read_stat = lambda pid: (lambda st: st and (names.get(pid, st[0]), *st[1:]))(was(pid))
        assert S.processes('fake-a') == [real.pid]
    finally:
        W._read_stat = was
        for p in (real, helper):
            p.kill(), p.wait()


def test_quit_waits_for_the_save():
    saves = TMP / 'saves/game'
    saves.mkdir(parents=True)
    # Writes for a second after it is let go, and says when it was done.
    p = start('fake-b', f'for i in $(seq 10); do echo $i > {saves}/s$i; sleep 0.1; done; '
                      f'touch {TMP}/done; {IDLE}')
    s = S.Standalone('fake-b', p.pid, [TMP / 'saves'])
    try:
        s.freeze()
        had = len(list(saves.iterdir()))
        reaper = threading.Thread(target=p.wait)
        reaper.start()
        assert s.quit()
        reaper.join(5)
        assert had < 10 == len(list(saves.iterdir())) and (TMP / 'done').exists()
        assert p.returncode == -signal.SIGINT
    finally:
        if p.returncode is None:
            p.kill()


def test_quit_ends_what_will_not_close():
    was = S.CLOSE_LIMIT
    p = deaf()
    assert S.close(S.Standalone('fake-a', p.pid).pids, 'fake-a', limit=0.5)
    assert until(lambda: p.returncode == -signal.SIGKILL) and S.CLOSE_LIMIT == was


def test_no_long_wait_for_rpcs3():
    # SDL catches the signal for it, and RPCS3 stays open.
    p = deaf()
    began = time.monotonic()
    assert S.close(lambda: [p.pid] if p.returncode is None else [], 'rpcs3')
    assert 1.5 < time.monotonic() - began < 4 and until(lambda: p.returncode == -signal.SIGKILL)


def test_a_game_that_never_stops_writing():
    folder = TMP / 'busy'
    folder.mkdir()
    stop = threading.Event()

    def write():
        while not stop.wait(0.05):
            (folder / 'log').write_text(str(time.time()))
    t = threading.Thread(target=write)
    t.start()
    try:
        assert S.wait_quiet([folder], quiet=0.5, limit=1.5) is False
    finally:
        stop.set(), t.join()
    assert S.wait_quiet([folder, TMP / 'none'], quiet=0.3) is True


def test_gaming_mode_takes_the_picture():
    """Asked where the game is shown; the file is written after the answer."""
    with tempfile.TemporaryDirectory() as d:
        ctl = Path(d) / 'gamescopectl'
        ctl.write_text('#!/bin/sh\n[ "$1 $GAMESCOPE_WAYLAND_DISPLAY $XDG_RUNTIME_DIR" = "screenshot gs-7 /run/x" ] || exit 1\n'
                       '(printf "\\211PNG half" > "$2"; sleep 0.3; printf "IEND\\256B\\140\\202" >> "$2") >/dev/null 2>&1 &\n')
        ctl.chmod(0o755)
        path = os.environ['PATH']
        shown = {**os.environ, 'GAMESCOPE_WAYLAND_DISPLAY': 'gs-7', 'XDG_RUNTIME_DIR': '/run/x'}
        plain = {k: v for k, v in os.environ.items() if k != 'GAMESCOPE_WAYLAND_DISPLAY'}
        procs = [subprocess.Popen([sys.executable, '-c', 'input()'], stdin=subprocess.PIPE, env=e)
                 for e in (plain, shown)]
        time.sleep(0.3)
        try:
            os.environ['PATH'] = f'{d}:{path}'
            assert S.gamescope_picture([procs[0].pid]) is None
            raw = S.gamescope_picture([p.pid for p in procs])
            assert raw and raw.startswith(b'\x89PNG half') and raw.endswith(b'IEND\xaeB`\x82'), raw
        finally:
            os.environ['PATH'] = path
            for p in procs:
                p.communicate(b'\n')


def test_no_picture_without_a_screen():
    s, was = S.Standalone('nothing-by-this-name'), dict(os.environ)
    try:
        os.environ['DISPLAY'] = ':987'
        assert s.screenshot() is None
    finally:
        os.environ.clear(), os.environ.update(was)


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
