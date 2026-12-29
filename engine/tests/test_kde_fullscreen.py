"""RetroArch's window is watched for on KDE, and only there, through a stand-in
busctl that records what KWin would have been asked."""
import os
import stat
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from romm_sync_engine import kde_fullscreen as kf  # noqa: E402

tmp = Path(tempfile.mkdtemp())
log = tmp / 'log'
busctl = tmp / 'busctl'


def stand_in(answer):
    busctl.write_text(f'''#!/bin/sh
echo "$@" >> {log}
case "$*" in *loadScript*) cp "$8" {tmp}/seen.js; {answer};; esac
''')
    busctl.chmod(busctl.stat().st_mode | stat.S_IEXEC)
    log.write_text('')


def env(desktop):
    return {'PATH': f'{tmp}:/usr/bin:/bin', 'XDG_CURRENT_DESKTOP': desktop}


left = lambda: [p for p in os.listdir(tempfile.gettempdir()) if p.startswith('ludo-kwin-')]
before = set(left())

stand_in('echo "i 7"')
for other in ('GNOME', '', 'gamescope'):
    assert kf.watch(env(other)) is False
assert log.read_text() == '', 'KWin is not looked for on other desktops'

kf.WATCH_S = 0.3
assert kf.watch(env('KDE')) is True
calls = log.read_text().splitlines()
assert 'loadScript' in calls[0] and calls[1].endswith('/Scripting/Script7 org.kde.kwin.Script run'), calls
js = (tmp / 'seen.js').read_text()
assert 'windowAdded' in js and '[700, 1500, 3000]' in js
assert '- born > 60000' in js, 'over by itself when Ludo is closed meanwhile'
assert '%' not in js
time.sleep(0.8)
last = log.read_text().splitlines()[-1]
assert 'unloadScript' in last and last.split()[-1] == calls[0].split()[-1], 'taken out again, by its own name'

# KWin refusing, or answering oddly, never stops a launch.
for answer in ('echo "i -1"', 'echo nonsense', 'exit 1'):
    stand_in(answer)
    assert kf.watch(env('ubuntu:KDE')) is False
    assert 'unloadScript' in log.read_text().splitlines()[-1]
assert kf.watch({'PATH': str(tmp / 'none'), 'XDG_CURRENT_DESKTOP': 'KDE'}) is False
assert set(left()) == before, 'its folder is removed'
print('ok')
