"""BIOS files follow what RomM has, without touching those that aren't its own.

A Vita font package renamed on RomM stayed here under its old name: the core
took it for the system firmware, and no game started.

Run with `python3 engine/tests/test_bios_sync.py`; the server is a stub.
"""
import hashlib
import os
import shutil
import sys
import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
HOME = tempfile.mkdtemp(prefix='ludo-bios-sync-')
os.environ['HOME'] = HOME

from romm_sync_engine import bios_sync, paths  # noqa: E402
from romm_sync_engine.bios_manager import BiosManager  # noqa: E402

FAILURES = []


def check(label, got, want):
    if got != want:
        FAILURES.append(label)
    print(('ok  ' if got == want else 'FAIL'), label, '' if got == want else f'{got!r} != {want!r}')


class Case:
    """A BIOS folder and a RomM: {slug: {file name: content}}."""

    NAMES = {'psvita': 'PlayStation Vita', 'ps2': 'PlayStation 2', 'psx': 'PlayStation', 'ngc': 'GameCube', 'sat': 'Saturn'}

    def __init__(self, url='http://romm'):
        self.root = Path(tempfile.mkdtemp(dir=HOME))
        (paths.machine_dir() / 'bios_files.json').unlink(missing_ok=True)
        self.romm, self.asked, self.broken, self.cut, self.page = {}, [], set(), False, None
        bm = self.bm = BiosManager.__new__(BiosManager)
        bm.system_dir, bm.log, bm.installed_bios = self.root, lambda _m: None, {}
        bm._platforms_cache, bm._platforms_cache_at = None, 0.0
        bm._platforms_lock = threading.Lock()
        bm.platform_aliases = {'playstation-vita': 'Sony - PlayStation Vita',
                               'psvita': 'Sony - PlayStation Vita',
                               'playstation-2': 'Sony - PlayStation 2',
                               'playstation': 'Sony - PlayStation'}
        bm.romm_client = SimpleNamespace(authenticated=True, base_url=url,
                                         session=SimpleNamespace(get=self.get))

    def platforms(self):
        return [{'slug': slug, 'name': self.NAMES[slug], 'firmware': [
            {'id': f'{slug}-{name}', 'file_name': name, 'file_size_bytes': len(data),
             'md5_hash': hashlib.md5(data).hexdigest()} for name, data in files.items()]}
            for slug, files in self.romm.items()]

    def get(self, url, **_):
        if url.endswith('/api/platforms'):
            return SimpleNamespace(status_code=200, json=self.platforms)
        slug, name = url.split('/firmware/')[1].split('/')[0].split('-', 1)
        self.asked.append(name)
        data = self.romm[slug][name]
        return SimpleNamespace(status_code=500 if name in self.broken else 200,
                               iter_content=lambda chunk_size: [self.page or (data[:-1] if self.cut else data)])

    def put(self, path, data):
        path = self.root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def server(self):
        self.bm.invalidate_platforms_cache()
        return bios_sync.server_files(self.platforms())

    def changes(self, slug, quick=False):
        return sorted((c.kind, c.old, c.name) for c in self.bm.sync().changes(self.server(), slug, quick))

    def apply(self, slug, only=None):
        name = self.NAMES[slug]
        done, failed = self.bm.sync().apply(
            self.server(), slug, lambda f, to: self.bm.download_bios_from_romm(name, f, to=to), only)
        return sorted(c.kind for c in done), failed

    def fetch(self, slug):
        self.server()
        return [self.bm.download_bios_from_romm(self.NAMES[slug], n) for n in self.romm[slug]]

    def files(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for p in self.root.rglob('*') if p.is_file()}


def renamed_vita_font():
    print('-- the case it is for')
    c = Case()
    c.romm['psvita'] = {'PSVUPDAT.PUP': b'system', 'font.pup': b'fonts!'}
    c.put('vita3k/PSVUPDAT.PUP', b'system')         # from before there was a record
    c.put('vita3k/PSP2UPDAT.PUP', b'fonts!')
    c.put('vita3k/notes.txt', b'mine..')
    want = {'vita3k/PSVUPDAT.PUP': b'system', 'vita3k/font.pup': b'fonts!', 'vita3k/notes.txt': b'mine..'}
    check('seen as renamed', c.changes('psvita'), [('renamed', 'PSP2UPDAT.PUP', 'font.pup')])
    check('applied', c.apply('psvita'), (['renamed'], []))
    check('...without a download', (c.asked, c.files()), ([], want))
    check('then nothing to offer', (c.changes('psvita'), c.changes('psvita', quick=True)), ([], []))

    c = Case()
    c.romm['psvita'] = {'font.pup': b'fonts!'}
    c.put('vita3k/PSP2UPDAT.PUP', b'fonts!')
    check('a plain download of the new name renames too', (c.fetch('psvita'), c.asked, c.files()),
          ([True], [], {'vita3k/font.pup': b'fonts!'}))

    c = Case()
    c.romm['psvita'] = {'font.pup': b'fonts!'}
    c.put('vita3k/PSP2UPDAT.PUP', b'fonts!')
    c.put('vita3k/font.pup', b'fonts!')
    check('both there: the old one goes', (c.changes('psvita'), c.apply('psvita'), list(c.files())),
          ([('removed', '', 'PSP2UPDAT.PUP')], (['removed'], []), ['vita3k/font.pup']))


def follows_romm():
    print('-- added, changed, removed')
    c = Case()
    c.romm['psx'] = {'a.bin': b'one', 'b.bin': b'two', 'c.bin': b'three'}
    check('downloaded', c.fetch('psx'), [True] * 3)
    check('nothing to offer', (c.changes('psx'), c.changes('psx', quick=True)), ([], []))
    c.put('mine.bin', b'three')
    c.romm['psx'] = {'a.bin': b'ONE!', 'b.bin': b'two', 'd.bin': b'four'}
    check('what moved', c.changes('psx'), [('added', '', 'd.bin'), ('changed', '', 'a.bin'), ('removed', '', 'c.bin')])
    check('the page knows without reading', c.changes('psx', quick=True),
          [('changed', '', 'a.bin'), ('removed', '', 'c.bin')])
    check('applied', c.apply('psx'), (['added', 'changed', 'removed'], []))
    check('the files', c.files(), {'a.bin': b'ONE!', 'b.bin': b'two', 'd.bin': b'four', 'mine.bin': b'three'})
    check('nothing left', c.changes('psx'), [])
    check('no copy kept of RomM\'s own', (paths.machine_dir() / 'replaced_bios').exists(), False)
    del c.romm['psx']
    check('the whole platform', (c.bm.sync().known_slugs(), len(c.changes('psx'))), (['psx'], 3))


def not_ours():
    print("-- the user's and the emulators' files")
    c = Case()
    c.romm['psx'] = {'a.bin': b'romm', 'eeprom.bin': b'new.'}
    c.put('a.bin', b'user')
    c.put('b.bin', b'user')
    c.put('eeprom.bin', b'save')
    check('one that differs is offered', c.changes('psx'), [('changed', '', 'a.bin')])
    c.apply('psx')
    check('...and kept', [p.read_bytes() for p in (paths.machine_dir() / 'replaced_bios/psx').iterdir()], [b'user'])
    check('the others stay', c.files(), {'a.bin': b'romm', 'b.bin': b'user', 'eeprom.bin': b'save'})
    c.put('a.bin', b'flashed by the emulator')
    check('written in by the emulator', c.changes('psx'), [])
    c.romm['psx'] = {}
    check('...it is not removed either', c.changes('psx'), [])

    c = Case()
    c.romm['ngc'] = {'IPL.bin': b'europe'}
    c.put('dolphin/USA/IPL.bin', b'usa')
    check('another region\'s, elsewhere', c.changes('ngc'), [])
    c.put('dolphin/EUR/IPL.bin', b'europe')
    check('the same one, elsewhere', c.changes('ngc'), [])

    c = Case()
    c.romm['psx'] = {'x.bin': b'same', 'z.bin': b'zzz'}
    c.romm['sat'] = {'x.bin': b'same'}
    c.fetch('psx')
    c.romm['psx'] = {'z.bin': b'zzz'}
    check('a file another platform still has', c.changes('psx'), [])
    c.bm.romm_client.base_url = 'http://another'
    del c.romm['sat']
    check('another server knows nothing of it', c.changes('psx'), [])

    c = Case()
    away = Path(tempfile.mkdtemp(dir=HOME)) / 'PSP2UPDAT.PUP'
    away.write_bytes(b'fonts!')
    c.romm['psvita'] = {'font.pup': b'fonts!', 'a.pup': b'new'}
    (c.root / 'vita3k').mkdir()
    (c.root / 'vita3k/PSP2UPDAT.PUP').symlink_to(away)
    (c.root / 'vita3k/a.pup').symlink_to(away)
    check('links are left alone', c.changes('psvita'), [('added', '', 'font.pup')])

    c = Case()
    c.romm['psx'] = {'eeprom.bin': b'new.'}
    c.fetch('psx')
    c.romm['psx'] = {'a.bin': b'x'}
    check('what an emulator saves in is never removed', c.changes('psx'), [('added', '', 'a.bin')])
    for n in (b'one', b'two'):
        c = Case()
        c.romm['ngc'] = {'x.bin': b'romm'}
        c.put('x.bin', n)
        c.apply('ngc')
    check('a copy never replaces another',
          sorted(p.read_bytes() for p in (paths.machine_dir() / 'replaced_bios/ngc').iterdir()), [b'one', b'two'])


def the_users_same_as_romms():
    print("-- a file of the user's that is the same as RomM's")
    kept = paths.machine_dir() / 'replaced_bios/psx'
    shutil.rmtree(kept, ignore_errors=True)
    c = Case()
    c.romm['psx'] = {'a.bin': b'same', 'b.bin': b'same2', 'C.bin': b'same3'}
    for name, data in c.romm['psx'].items():
        c.put(name, data)
    check('nothing to offer', c.changes('psx'), [])
    c.romm['psx'] = {'b.bin': b'other', 'c.bin': b'same3'}
    check('never removed or renamed', c.changes('psx'), [('changed', '', 'b.bin')])
    c.apply('psx')
    check('replaced with a copy', [p.read_bytes() for p in kept.iterdir()], [b'same2'])
    check('the files', c.files(), {'a.bin': b'same', 'b.bin': b'other', 'C.bin': b'same3'})
    c.romm['psx'] = {'c.bin': b'same3'}
    check('from then on it is RomM\'s', c.changes('psx'), [('removed', '', 'b.bin')])

    c = Case()
    c.romm['psx'] = {'Bios.bin': b'AAAA'}
    c.fetch('psx')
    c.romm['psx'] = {'bios.bin': b'BBBB'}
    c.apply('psx')
    check('other capitals and other content: both are followed',
          (c.changes('psx'), c.apply('psx'), c.files()),
          ([('changed', '', 'bios.bin')], (['changed'], []), {'bios.bin': b'BBBB'}))


def names_matter():
    print('-- an emulator looks for its BIOS by name')
    c = Case()
    c.romm['ps2'] = {'ps2-0200a.bin': b'bios'}
    c.put('pcsx2/bios/SCPH-70012.bin', b'bios')
    check('a download leaves the user\'s copy', (c.fetch('ps2'), c.files()),
          ([True], {'pcsx2/bios/SCPH-70012.bin': b'bios', 'pcsx2/bios/ps2-0200a.bin': b'bios'}))
    check('...and nothing is offered about it', c.changes('ps2'), [])
    c.romm['ps2'] = {'new name.bin': b'bios'}
    check('one from RomM is renamed only when asked', (c.fetch('ps2'), len(c.files())), ([True], 3))
    check('...then the old one can go', c.changes('ps2'), [('removed', '', 'ps2-0200a.bin')])

    c = Case()
    c.romm['psx'] = {'SCPH1.BIN': b'one'}
    c.fetch('psx')
    c.romm['psx'] = {'scph1.bin': b'one'}
    check('other capitals', (c.changes('psx'), c.apply('psx'), list(c.files())),
          ([('renamed', 'SCPH1.BIN', 'scph1.bin')], (['renamed'], []), ['scph1.bin']))
    check('...once', c.changes('psx'), [])

    c = Case()
    c.romm = {'psx': {'fw.bin': b'one'}, 'sat': {'fw.bin': b'two'}}
    c.fetch('psx')
    c.apply('sat')
    check('two platforms, one name: the loser sees it', c.changes('psx'), [('changed', '', 'fw.bin')])


def only_what_was_shown():
    print('-- only what the user saw is done')
    c = Case()
    c.romm['psx'] = {'a.bin': b'one', 'b.bin': b'two'}
    c.fetch('psx')
    c.romm['psx'] = {'c.bin': b'three'}
    check('the rest waits', (c.apply('psx', {('removed', '', 'a.bin')}), sorted(c.files())),
          ((['removed'], []), ['b.bin']))
    check('...and is still offered', c.changes('psx'), [('added', '', 'c.bin'), ('removed', '', 'b.bin')])


def bad_answers():
    print('-- a server that is broken, or hostile')
    c = Case()
    c.romm['psx'] = {'old.bin': b'good'}
    c.fetch('psx')
    c.romm['psx'] = {'new.bin': b'good2'}
    c.cut = True
    check('a new file cut short does not remove the old', (c.apply('psx'), c.files()),
          (([], ['new.bin']), {'old.bin': b'good'}))
    c.cut, c.page = False, b'<html'
    check('nor does another content of the same size', (c.apply('psx'), c.files()),
          (([], ['new.bin']), {'old.bin': b'good'}))
    c.page = None
    c.put('old.bin', b'')
    c.romm['psx'] = {'old.bin': b'good'}
    check('emptied by a power cut', (c.changes('psx'), c.apply('psx'), c.files()),
          ([('changed', '', 'old.bin')], (['changed'], []), {'old.bin': b'good'}))
    c.romm['psx'] = {'../../out.bin': b'x'}
    check('a name that leads out is not downloaded', (c.fetch('psx'), (c.root.parent.parent / 'out.bin').exists()),
          ([False], False))
    out = Path(tempfile.mkdtemp(dir=HOME))
    c.NAMES = {**c.NAMES, str(out): 'Evil'}
    c.romm = {str(out): {'old.bin': b'evil'}}
    check('nor a platform that does', (c.changes(str(out)), list(out.iterdir())), ([], []))


def failures():
    print('-- what goes wrong')
    c = Case()
    c.romm['psx'] = {'a.bin': b'one', 'c.bin': b'three'}
    c.fetch('psx')
    c.romm['psx'] = {'a.bin': b'ONE!', 'b.bin': b'two'}
    c.broken = {'b.bin'}
    done, failed = c.apply('psx')
    check('nothing is removed while a file is missing', (done, failed, 'c.bin' in c.files()),
          (['changed'], ['b.bin'], True))
    c.broken = set()
    check('the next time does the rest', (c.apply('psx'), sorted(c.files())),
          ((['added', 'removed'], []), ['a.bin', 'b.bin']))
    c.romm['psx']['a.bin'] = b'a longer one'
    c.cut = True
    check('cut short, it replaces nothing', (c.apply('psx'), c.files()['a.bin']), (([], ['a.bin']), b'ONE!'))
    check('no leftovers', [p for p in c.files() if p.endswith('.part')], [])
    c.cut = False
    (paths.machine_dir() / 'bios_files.json').write_text('{not json')
    check('a damaged record', c.changes('psx'), [('changed', '', 'a.bin')])
    c = Case()
    c.romm['psx'] = {'../out.bin': b'x'}
    check('a name that leads out', c.changes('psx'), [])


def main():
    for test in (renamed_vita_font, follows_romm, not_ours, the_users_same_as_romms, names_matter, only_what_was_shown,
                 bad_answers, failures):
        test()
    shutil.rmtree(HOME, ignore_errors=True)
    print(f'\n{len(FAILURES)} FAILED: {FAILURES}' if FAILURES else '\nall passed')
    return 1 if FAILURES else 0


if __name__ == '__main__':
    sys.exit(main())
