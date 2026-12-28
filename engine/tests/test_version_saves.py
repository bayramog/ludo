"""A grouped game's versions: whose save is it, and what does RomM get told?

Run with `python3 engine/tests/test_version_saves.py`.
"""
import sys
import tempfile
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from romm_sync_engine import shadps4, sync_core  # noqa: E402
import test_ps4_saves as ps4  # noqa: E402
import test_wii_saves as wii  # noqa: E402

check, FAILURES = wii.check, wii.FAILURES
US, EU, WORLD = 'CUSA00744', 'CUSA00265', 'World@P1'
MAIN, FOLDER, OTHER = 100, 101, 102


class Device:
    """A PS4 tile: ROM 100 is an archive RomM shows, 101 and 102 unpacked games."""

    def __init__(self, tmp, versions, last='', main=None):
        self.tmp, self.base, self.logs = tmp, tmp / 'shadPS4', []
        sync_core.cache_dir = lambda: tmp / 'cache'
        shadps4.is_running = lambda: False
        here = {}
        for i, title in versions.items():
            root = tmp / f'roms/{i}'
            ps4.game(root, title=title)
            here[str(i)] = {'local_path': str(root), 'file_name': root.name}
        if main:
            ps4.game(tmp / 'roms/main', title=main)
        self.tile = {
            'rom_id': MAIN, 'platform_slug': 'ps4', 'is_downloaded': True,
            'local_path': str(tmp / 'roms/main') if main else here[str(min(versions))]['local_path'],
            'romm_data': {'files': [{'id': 900, 'file_name': 'main.zip'}]},
            '_sibling_files': [{'id': FOLDER}, {'id': OTHER}], '_variant_downloads': here}
        m = self.m = wii.manager(tmp / 'saves', tmp)
        games = [self.tile]
        m.get_games = lambda: games
        m._shadps4_data_dir = lambda: self.base
        m.retroarch.ps4_on_core = lambda: False
        m.log = self.logs.append
        m.save_download_blocked = set()
        self.last = str(last)
        m.settings = types.SimpleNamespace(get=lambda sec, key, d='': (
            self.last if (sec, key) == ('LastVersion', str(MAIN)) else d))

    def folder(self, title):
        return self.base / 'home/1000/savedata' / title

    def save(self, title, data=b'x', age=0):
        ps4.save(self.folder(title), WORLD, data)
        ps4.aged(self.folder(title), -age)

    def rows(self):
        return self.m._folder_inventory_entries()

    def ids(self):
        return [r['rom_id'] for r in self.rows()]


def op(rom, action='download', when='2020-01-01T00:00:00+00:00', h='S', save=1):
    return {'rom_id': rom, 'slot': 'autosave', 'action': action, 'save_id': save,
            'server_updated_at': when, 'server_content_hash': h}


def filed_under(tmp):
    d = Device(tmp / 'one', {FOLDER: EU})
    d.save(EU)
    check('the save goes under the version on disk', d.ids(), [FOLDER])
    check('which the older id still leads to', d.m._ps4_title(MAIN), EU)
    check('a sync of the tile covers every version', d.m._tile_scope(MAIN), {MAIN, FOLDER, OTHER})

    d = Device(tmp / 'both', {FOLDER: EU, OTHER: EU}, last=OTHER, main=EU)
    d.save(EU)
    check('one save, under the version played last', d.ids(), [OTHER])
    d.last = str(MAIN)
    check('the main one when that was played', d.ids(), [MAIN])

    d = Device(tmp / 'editions', {FOLDER: US}, last=FOLDER, main=EU)
    d.save(US, b'us')
    d.save(EU, b'eu')
    check('two editions keep a save each', d.ids(), [FOLDER, MAIN])
    check('each is its own', [d.m._ps4_title(i) for i in (FOLDER, MAIN)], [US, EU])
    check('and belongs to its own ROM', d.m._same_save_ids(MAIN), {MAIN})
    single = Device(tmp / 'plain', {FOLDER: EU})
    single.tile.update(_variant_downloads={}, _sibling_files=[])
    single.save(EU)
    check('a game with one version is as before', single.ids(), [MAIN])


def newest_wins(tmp):
    d = Device(tmp / 'pick', {FOLDER: EU})
    d.save(EU)
    rows, up = d.rows(), op(FOLDER, 'upload', None)
    old, new = op(MAIN), op(MAIN, when='2099-01-01T00:00:00+00:00', save=9)
    check('an older save on another version stays there', d.m._pick_tile_saves([up, old], rows), [up])
    check('a newer one comes down', d.m._pick_tile_saves([up, new], rows), [new])
    d.m._foreign_saves = {9}
    check('unless it proved to be another edition\'s', d.m._pick_tile_saves([up, new], rows), [up])

    d = Device(tmp / 'pick2', {FOLDER: US}, last=FOLDER, main=EU)
    d.save(US)
    d.save(EU)
    a, b = op(FOLDER, 'upload', None), op(MAIN, when='2099-01-01T00:00:00+00:00')
    check('editions do not push each other out', d.m._pick_tile_saves([a, b], d.rows()), [a, b])


def deleted_saves(tmp):
    d = Device(tmp / 'block', {FOLDER: EU})
    d.m._save_save_download_block = lambda: None
    d.m.block_save_downloads(MAIN)
    check('deleting a game\'s saves holds for its versions', d.m._save_downloads_blocked(FOLDER), True)
    d.m.unblock_save_downloads(FOLDER)
    check('until one is downloaded again', d.m._save_downloads_blocked(FOLDER), False)


def before_a_start(tmp):
    d = Device(tmp / 'start', {FOLDER: EU, OTHER: EU}, last=FOLDER)
    d.save(EU)
    [row] = d.rows()
    check('the save here is known under any version of it',
          d.m._folder_unit_hash(OTHER), row['content_hash'])


def downloaded_since(tmp):
    d = Device(tmp / 'index', {FOLDER: EU})
    d.tile.update(_variant_downloads={}, _sibling_files=[])
    check('an id nothing holds', d.m._game_for_rom(OTHER), None)
    d.tile['_variant_downloads'] = {str(OTHER): {'local_path': str(tmp)}}
    check('a version downloaded since is found', d.m._game_for_rom(OTHER) is d.tile, True)


def told_romm(tmp):
    """RomM hears a save is here once it is, not when it was downloaded."""
    def run(name, zipped, title=EU):
        d = Device(tmp / name, {FOLDER: title})
        said = []

        def download(save_id, kind, target, device_id=None, session_id=None):
            if device_id:
                said.append('early')
            Path(target).write_bytes(zipped.read_bytes())
            return True
        d.m.romm_client = types.SimpleNamespace(
            download_save_by_id=download,
            confirm_save_downloaded=lambda *a, **k: said.append(a[:3]))
        ok = d.m._restore_folder_save(
            {'rom_id': FOLDER, 'save_id': 5, 'file_name': 'autosave.zip'}, 'dev', None)
        return d, ok, said
    good = ps4.server_zip(tmp / 'good.zip', {f'{EU}/{WORLD}/db/1.ldb': b'new',
                                           f'{EU}/{WORLD}/sce_sys/param.sfo': ps4.SAVE_SFO})
    if not _reads(good, EU):
        good = ps4.server_zip(tmp / 'good.zip', {f'{WORLD}/db/1.ldb': b'new',
                                               f'{WORLD}/sce_sys/param.sfo': ps4.SAVE_SFO})
    d, ok, said = run('ok', good)
    check('a restored save is confirmed', (ok, said), (True, [(5, 'saves', 'dev')]))
    bad = tmp / 'bad.zip'
    bad.write_bytes(b'nope')
    d, ok, said = run('bad', bad)
    check('one that would not unpack is not', (ok, said), (False, []))
    check('and is remembered as not this game\'s', d.m._foreign_saves, {5})
    d, _, _ = run('gone', good)
    d.m._game_for_rom, d.logs[:] = lambda rom_id: None, []
    check('a ROM no game here holds is no 3DS game',
          (d.m._restore_folder_save({'rom_id': 555, 'save_id': 6, 'file_name': 'a.zip'}, 'dev', None),
           any('no game here' in str(line) for line in d.logs)), (False, True))


def _reads(path, title):
    try:
        return bool(shadps4.read(path, title)[0])
    except ValueError:
        return False


def channels(tmp):
    d = Device(tmp / 'files', {FOLDER: EU})
    asked = []
    d.m.romm_client = types.SimpleNamespace(
        rom_files=lambda i: asked.append(i) or [{'id': 901, 'file_name': 'eboot.bin'}])
    view = d.m._version_for_rom(FOLDER)
    check('a version\'s channel is its own file\'s',
          [d.m._unit_rom_file(view)['id'] for _ in range(2)], [901, 901])
    check('asked for once', asked, [FOLDER])
    d.m.romm_client.rom_files = lambda i: None
    d.m._version_files = {}
    check('no answer leaves it to the older path', d.m._unit_rom_file(view), None)


def main():
    keep = sync_core.cache_dir, shadps4.is_running
    try:
        with tempfile.TemporaryDirectory() as td:
            for step in (filed_under, newest_wins, deleted_saves, before_a_start,
                         downloaded_since, told_romm, channels):
                (Path(td) / step.__name__).mkdir()
                step(Path(td) / step.__name__)
    finally:
        sync_core.cache_dir, shadps4.is_running = keep
    print(f"{len(FAILURES)} failure(s)" if FAILURES else 'ok')
    return 1 if FAILURES else 0


if __name__ == '__main__':
    sys.exit(main())
