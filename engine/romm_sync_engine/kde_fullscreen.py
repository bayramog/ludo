"""Making sure RetroArch really starts full screen on KDE.

RetroArch asks for full screen once, while its window is still being set up.
Now and then that ends with an ordinary window as large as the screen, its
corner in the middle of it, and nothing asks again. So KWin itself is given a
small script for the launch: a RetroArch window that isn't full screen soon
after it appeared is made so. Only new windows, and only at first: a player
who leaves full screen later meant it.
"""
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading

# After a window appears, in ms. Not at once: full screen takes a moment.
CHECKS_MS = (700, 1500, 3000)
# How long a launch may take to show its window (a first run is slow).
WATCH_S = 60

# It ends by itself as well: Ludo may be closed before it can take it out.
SCRIPT = """
const timers = [];
const born = Date.now();
function look(w) {
  if (w.deleted || w.fullScreen) return;
  // Off first: KWin may believe it has asked already, and "on" does nothing.
  w.fullScreen = false;
  w.fullScreen = true;
}
workspace.windowAdded.connect((w) => {
  if (Date.now() - born > %d) return;
  if (!w.normalWindow || !/retroarch/i.test(w.resourceClass + " " + w.desktopFileName)) return;
  for (const ms of %s) {
    const t = new QTimer();
    t.singleShot = true;
    t.interval = ms;
    t.timeout.connect(() => look(w));
    t.start();
    timers.push(t);
  }
});
""" % (WATCH_S * 1000, list(CHECKS_MS))


def _call(env, *args):
    done = subprocess.run(['busctl', '--user', 'call', 'org.kde.KWin', *args],
                          env=env, capture_output=True, text=True, timeout=2, check=True)
    return done.stdout


def watch(env):
    """Start watching for the window of the RetroArch about to be launched.

    True when KWin took the script. Never raises, never holds up a launch for
    long, and leaves nothing behind in KWin.
    """
    if 'KDE' not in (env.get('XDG_CURRENT_DESKTOP') or '').upper().split(':'):
        return False
    if not shutil.which('busctl', path=env.get('PATH')):
        return False
    folder = tempfile.mkdtemp(prefix='ludo-kwin-')
    name = os.path.basename(folder)
    try:
        path = os.path.join(folder, 'fullscreen.js')
        with open(path, 'w') as f:
            f.write(SCRIPT)
        out = _call(env, '/Scripting', 'org.kde.kwin.Scripting', 'loadScript', 'ss', path, name)
        number = re.fullmatch(r'i (\d+)', out.strip())
        if not number:
            raise RuntimeError(f'not loaded: {out.strip()}')
        _call(env, f'/Scripting/Script{number[1]}', 'org.kde.kwin.Script', 'run')
    except Exception as e:
        logging.debug(f"KWin can't watch for the game's window: {e}")
        _unload(env, name)
        return False
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    timer = threading.Timer(WATCH_S, _unload, (env, name))
    timer.daemon = True
    timer.start()
    return True


def _unload(env, name):
    try:
        _call(env, '/Scripting', 'org.kde.kwin.Scripting', 'unloadScript', 's', name)
    except Exception:
        pass
