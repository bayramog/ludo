"""A core's data files come with it: Dolphin said at every start that
codehandler.bin was missing.

The system folder is shared with standalone emulators and the user's BIOS
files, so what is there must stay as it is.

Run with `python3 engine/tests/test_core_system_files.py`; all HTTP is stubbed.
"""
import io
import itertools
import sys
import tempfile
import threading
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import requests  # noqa: E402

from romm_sync_engine import core_system_files, sync_core  # noqa: E402
from romm_sync_engine.sync_core import RetroArchInterface  # noqa: E402

FAILURES = []
MARK = 'dolphin-emu/Sys/codehandler.bin'
IPL = 'dolphin-emu/Sys/GC/EUR/IPL.bin'
INFO = f'''firmware0_desc = "Dolphin 'Sys' folder"
firmware0_path = "{MARK}"
firmware0_opt = "false"
firmware0_url = "Dolphin.zip"
firmware1_path = "{IPL}"
firmware1_opt = "true"
'''
FILES = {MARK: b'code', 'dolphin-emu/Sys/GameSettings/GM4.ini': b'fixes', IPL: b'not a real one'}


def check(label, got, want):
    if got != want:
        FAILURES.append(label)
    print(('ok  ' if got == want else 'FAIL'), label, '' if got == want else f'{got!r} != {want!r}')


def archive(files, how=zipfile.ZIP_STORED):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', how) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return out.getvalue()


class Case:
    """An interface over a folder of its own; ``serve`` is what the site sends."""

    def __init__(self, folder, serve, info=INFO, executable='flatpak:org.libretro.RetroArch'):
        self.system = Path(folder) / 'system'
        self.system.mkdir(exist_ok=True)
        self.serve, self.asked = serve, []
        ra = self.ra = RetroArchInterface.__new__(RetroArchInterface)
        ra.retroarch_executable = executable
        ra.bios_manager = mock.Mock(ensure_system_directory=lambda: self.system)
        ra._core_info_text = lambda core, fetch=False: info if core == 'dolphin' else ''

    def get(self, url, **_):
        self.asked.append(url)
        if isinstance(self.serve, Exception):
            raise self.serve
        r = mock.MagicMock(url=url, history=())
        r.__enter__.return_value = r
        r.iter_content.return_value = [self.serve]
        return r

    def add(self, core='dolphin', **kwargs):
        with mock.patch.object(core_system_files.requests, 'get', side_effect=self.get):
            return self.ra.add_core_system_files(core, **kwargs)

    def here(self):
        return {p.relative_to(self.system).as_posix(): p.read_bytes()
                for p in self.system.rglob('*') if p.is_file()}


def case(name):
    def run(f):
        print(f'-- {name}')
        with tempfile.TemporaryDirectory() as t:
            f(t)
    return run


def main():
    good = archive(FILES)

    @case('nothing there')
    def _(t):
        c = Case(t, good)
        check('added', c.add(), (['Dolphin.zip'], []))
        check('all of it, and nothing else', c.here(), FILES)
        check('from libretro', c.asked, ['https://buildbot.libretro.com/assets/system/Dolphin.zip'])
        check('once', (c.add(), len(c.asked)), (([], []), 1))
        check('a core that needs nothing', (c.add('snes9x'), len(c.asked)), (([], []), 1))

    @case("the user's files stay")
    def _(t):
        c = Case(t, good)
        for name, data in ((IPL, b'my BIOS'), ('pcsx2/bios/ps2.bin', b'standalone'), ('scph.bin', b'psx')):
            (c.system / name).parent.mkdir(parents=True, exist_ok=True)
            (c.system / name).write_bytes(data)
        c.add()
        check('kept, the rest added', c.here(), {**FILES, IPL: b'my BIOS', 'scph.bin': b'psx',
                                                'pcsx2/bios/ps2.bin': b'standalone'})

    @case('there already')
    def _(t):
        c = Case(t, good)
        (c.system / MARK).parent.mkdir(parents=True)
        (c.system / MARK).write_bytes(b'mine')
        check('no download', (c.add(), c.asked, c.here()), (([], []), [], {MARK: b'mine'}))

    @case("a link to a standalone emulator's files")
    def _(t):
        c = Case(t, good)
        theirs = Path(t) / 'standalone'
        theirs.mkdir()
        (c.system / 'dolphin-emu').symlink_to(theirs)
        check('left alone, not even downloaded', (c.add(), list(theirs.iterdir()), c.asked),
              (([], ['Dolphin.zip']), [], []))

    @case('emptied by a power cut')
    def _(t):
        c = Case(t, good)
        (c.system / MARK).parent.mkdir(parents=True)
        (c.system / MARK).touch()
        check('put right', (c.add(), c.here()), ((['Dolphin.zip'], []), FILES))

    @case('a failed install')
    def _(t):
        c = Case(t, requests.ConnectionError('offline'))
        check('said', c.add(installing=True), ([], ['Dolphin.zip']))
        c.serve = good
        check('the first launch tries again', c.add(), (['Dolphin.zip'], []))

    @case('RetroDECK has its own')
    def _(t):
        c = Case(t, good, executable='flatpak:net.retrodeck.retrodeck')
        check('nothing asked', (c.add(), c.asked), (([], []), []))

    @case('out of reach')
    def _(t):
        c = Case(t, requests.ConnectionError('offline'))
        check('said', c.add(), ([], ['Dolphin.zip']))
        check('the next launch does not wait for it', (c.add(), len(c.asked)), (([], ['Dolphin.zip']), 1))
        c.serve = good
        check('an install asks again', c.add(installing=True), (['Dolphin.zip'], []))

    @case('stopped half-way')
    def _(t):
        c = Case(t, good)
        real = core_system_files.os.replace

        def replace(src, dst):
            if dst.name == 'codehandler.bin':
                raise OSError('unplugged')
            real(src, dst)
        with mock.patch.object(core_system_files.os, 'replace', replace):
            check('said', c.add(), ([], ['Dolphin.zip']))
        check('what tells it is done is not there', c.here(), {k: v for k, v in FILES.items() if k != MARK})
        check('finished the next time', (c.add(installing=True), c.here()), ((['Dolphin.zip'], []), FILES))

    for name, bad in (('damaged', good[:-40]), ('leading out', archive({**FILES, '../out': b'x'})),
                      ('absolute', archive({**FILES, '/tmp/ludo-out': b'x'})),
                      ('without the file it is for', archive({'other': b'x'}))):
        @case(f'an archive that is {name}')
        def _(t):
            c = Case(t, bad)
            check('refused, nothing written', (c.add(), c.here(), (Path(t) / 'out').exists()),
                  (([], ['Dolphin.zip']), {}, False))

    @case('limits of the download')
    def _(t):
        c = Case(t, good)
        with mock.patch.object(core_system_files, 'https_only', side_effect=requests.ConnectionError('http')):
            check('not HTTPS', (c.add(), c.here()), (([], ['Dolphin.zip']), {}))
        with mock.patch.object(core_system_files.time, 'monotonic', side_effect=itertools.count(0, 1000)):
            check('too slow', (c.add(installing=True), c.here()), (([], ['Dolphin.zip']), {}))
        # Small to download, big once open.
        c.serve = archive({**FILES, 'big': bytes(100_000)}, zipfile.ZIP_DEFLATED)
        with mock.patch.object(core_system_files, 'SIZE_LIMIT', 50_000):
            check('holds too much', (len(c.serve) < 50_000, c.add(installing=True), c.here()),
                  (True, ([], ['Dolphin.zip']), {}))

    @case('too big, or no room')
    def _(t):
        c = Case(t, good)
        with mock.patch.object(core_system_files, 'SIZE_LIMIT', 10):
            check('too big', (c.add(), c.here()), (([], ['Dolphin.zip']), {}))
        with mock.patch.object(core_system_files.shutil, 'disk_usage', return_value=mock.Mock(free=5)):
            check('no room', (c.add(installing=True), c.here()), (([], ['Dolphin.zip']), {}))

    check('an archive of elsewhere is not one',
          core_system_files.needed('firmware0_path = "a"\nfirmware0_url = "../x.zip"\n', '/nowhere'), {})
    check('nor a file of elsewhere',
          core_system_files.needed('firmware0_path = "../a"\nfirmware0_url = "x.zip"\n', '/nowhere'), {})

    # ── where a core's .info is read ──
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / 'b.zip').write_bytes(archive({'dolphin_libretro.info': b'new'}))
        for core in ('dolphin', 'homemade'):
            (t / f'{core}_libretro.info').write_text('old')
        ra = RetroArchInterface.__new__(RetroArchInterface)
        ra._info_bundle = lambda fetch=False: t / 'b.zip'
        ra.find_retroarch_config_dir = ra._configured_info_dir = lambda *_: t
        check('the .info: libretro\'s, else RetroArch\'s, else none',
              [ra._core_info_text(c) for c in ('dolphin', 'homemade', 'gone')], ['new', 'old', ''])
        release, fetched = threading.Event(), threading.Event()

        def slow(fetch=False):
            if fetch:
                release.wait(5)
                fetched.set()
        ra._info_bundle = slow
        check('a launch does not wait for the bundle', (ra._core_info_text('dolphin'), fetched.is_set()),
              ('old', False))
        release.set()
        check('but gets it for the next', fetched.wait(5), True)
    print(f"\n{'all passed' if not FAILURES else f'{len(FAILURES)} FAILED: {FAILURES}'}")
    return 1 if FAILURES else 0


if __name__ == '__main__':
    sys.exit(main())
