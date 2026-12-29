"""What Ludo says it can install, and the two facts the UI words its advice from.

`python3 engine/tests/test_emulator_install_support.py`.

On an ARM handheld with no flatpak the wizard told the user that playing needs
"RetroArch or RetroDECK" and then, after a dash, "flatpak is not available on
this system". RetroDECK does not exist for ARM, and the reason said nothing a
person could act on. The UI now builds its sentence from `flatpak` and
`retrodeck`, so both have to be right on every path out of the function — an
early return that drops them reads in the UI as "RetroDECK exists here".
"""
import io
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import sync_core  # noqa: E402
from romm_sync_engine.sync_core import RetroArchInterface  # noqa: E402
from romm_sync_engine.updates import failure  # noqa: E402

FAILURES = []


def check(name, got, want):
    ok = got == want
    if not ok:
        FAILURES.append(name)
    print(f"{'ok  ' if ok else 'FAIL'} {name}: got={got!r} want={want!r}")


def support(machine, flatpak, exe='', euid=1000, platform='linux'):
    ra = RetroArchInterface.__new__(RetroArchInterface)
    ra.retroarch_executable = exe
    which = lambda name: '/usr/bin/flatpak' if (flatpak and name == 'flatpak') else None
    with mock.patch('platform.machine', return_value=machine), \
         mock.patch.object(sync_core.shutil, 'which', which), \
         mock.patch.object(sync_core.sys, 'platform', platform), \
         mock.patch.object(sync_core.os, 'geteuid', lambda: euid, create=True):
        return ra.emulator_install_support()


def status_of(key, machine='x86_64', flatpak=True, exe=None, euid=1000, platform='linux'):
    """The console offered for `key`, '' when it can't be installed."""
    ra = RetroArchInterface.__new__(RetroArchInterface)
    ra.settings = SimpleNamespace(get=lambda section, key, default="": default)
    which = lambda name: '/usr/bin/flatpak' if (flatpak and name == 'flatpak') else None
    with mock.patch('platform.machine', return_value=machine), \
         mock.patch.object(sync_core.shutil, 'which', which), \
         mock.patch.object(sync_core.sys, 'platform', platform), \
         mock.patch.object(sync_core.os, 'geteuid', lambda: euid, create=True), \
         mock.patch.object(sync_core, 'find_standalone_executable', lambda *a, **k: exe), \
         mock.patch.object(RetroArchInterface, 'standalone_emulator_status', lambda *a: None):
        return next(e['installable'] for e in ra.standalone_emulators_status() if e['key'] == key)


def install(app_id, free=50 << 30, size=100 << 20, found='flatpak:x', code=0, machine='x86_64'):
    """(answer, the flatpak commands run) of an install where nothing is real."""
    ra = RetroArchInterface.__new__(RetroArchInterface)
    ra.settings, ra.retroarch_executable, ran = None, '', []

    def popen(cmd, **_):
        ran.append(cmd)
        out = io.StringIO('Installing 1/1… 50%\nerror: Unable to load summary\n' if code else 'Installing 1/1… 50%\n')
        return SimpleNamespace(stdout=out, wait=lambda timeout=None: code, returncode=code, kill=lambda: None)
    with mock.patch('platform.machine', return_value=machine), \
         mock.patch.object(sync_core.shutil, 'which', lambda n: '/usr/bin/' + n), \
         mock.patch.object(sync_core.shutil, 'disk_usage', lambda p: SimpleNamespace(free=free)), \
         mock.patch.object(sync_core.sys, 'platform', 'linux'), \
         mock.patch.object(sync_core.os, 'geteuid', lambda: 1000, create=True), \
         mock.patch('subprocess.run', lambda *a, **k: None), \
         mock.patch('subprocess.Popen', popen), \
         mock.patch.object(sync_core, 'find_standalone_executable', lambda *a, **k: found), \
         mock.patch.multiple(RetroArchInterface, emulator_status=lambda s: {}, refresh_installation=lambda s: {},
                             _host_subprocess_env=lambda s: {}, _probe_install_size=lambda s, e, a: (size, [size])):
        return ra.install_emulator(app_id=app_id), ran


def standalones():
    check('offered: PCSX2', status_of('pcsx2'), 'PlayStation 2')
    check('offered: shadPS4', status_of('shadps4'), 'PlayStation 4')
    check('offered: Dolphin', status_of('dolphin'), 'GameCube / Wii')
    check('offered: no Switch emulator', [status_of(k) for k in ('eden', 'ryujinx')], ['', ''])
    for name, kw in (('installed', {'exe': '/x'}), ('arm', {'machine': 'aarch64'}), ('no flatpak', {'flatpak': False}),
                     ('root', {'euid': 0}), ('not linux', {'platform': 'win32'})):
        check(f'not offered: {name}', status_of('pcsx2', **kw), '')

    r, ran = install('net.pcsx2.PCSX2')
    check('install: works without RetroArch', r['success'], True)
    check('install: for this user, from Flathub', ran,
          [['flatpak', 'install', '--user', '-y', 'flathub', 'net.pcsx2.PCSX2']])
    r, ran = install('net.pcsx2.PCSX2', free=200 << 20)
    check('no space: nothing downloaded', (r['success'], ran), (False, []))
    check('no space: said as such', failure(r['message'])['why'], 'space')
    check('failed: flatpak says why', install('net.pcsx2.PCSX2', code=1)[0]['message'], 'error: Unable to load summary')
    check('installed but not found: not a success', install('net.pcsx2.PCSX2', found=None)[0]['success'], False)
    r, ran = install('net.pcsx2.PCSX2', machine='aarch64')
    check('arm: refused', (r['success'], ran), (False, []))
    r, ran = install('dev.eden_emu.eden')
    check('not on the list: refused', (r['success'], ran), (False, []))


def main():
    standalones()
    s = support('aarch64', flatpak=False)
    check('arm, no flatpak: cannot install', s['available'], False)
    check('arm, no flatpak: flatpak fact', s['flatpak'], False)
    check('arm, no flatpak: no RetroDECK here', s['retrodeck'], False)
    check('arm, no flatpak: reason names Flatpak', 'Flatpak' in s['reason'], True)
    # Ludo supports the flatpak builds only; a distro package is not advice.
    low = s['reason'].lower()
    check('arm, no flatpak: no distro package hint',
          any(w in low for w in ('pacman', 'apt', 'dnf', 'package manager')), False)

    s = support('aarch64', flatpak=True)
    check('arm, flatpak: can install', s['available'], True)
    check('arm, flatpak: still no RetroDECK', s['retrodeck'], False)
    check('arm, flatpak: flatpak fact', s['flatpak'], True)
    check('arm: installs RetroArch', (s['app_id'], s['name']), ('org.libretro.RetroArch', 'RetroArch'))

    s = support('x86_64', flatpak=True)
    check('x86, flatpak: can install', s['available'], True)
    check('x86, flatpak: RetroDECK exists', s['retrodeck'], True)
    check('x86: installs RetroDECK', (s['app_id'], s['name']), ('net.retrodeck.retrodeck', 'RetroDECK'))

    s = support('x86_64', flatpak=False)
    check('x86, no flatpak: cannot install', s['available'], False)
    check('x86, no flatpak: RetroDECK exists', s['retrodeck'], True)

    # Every refusal carries the facts, not just the no-flatpak one.
    for name, s in (
        ('already installed', support('aarch64', True, exe='/usr/bin/retroarch')),
        ('root', support('aarch64', True, euid=0)),
        ('not linux', support('AMD64', True, platform='win32')),
    ):
        check(f'{name}: refused', s['available'], False)
        check(f'{name}: carries flatpak', 'flatpak' in s, True)
        check(f'{name}: no RetroDECK', s['retrodeck'], False)
        check(f'{name}: names RetroArch', s['name'], 'RetroArch')

    print(f"\n{'FAILED: ' + ', '.join(FAILURES) if FAILURES else 'all passed'}")
    return 1 if FAILURES else 0


if __name__ == '__main__':
    sys.exit(main())
