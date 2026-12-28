"""PS4 on RetroArch's shadPS4 core: when it is used, and where its saves are.

Run with `python3 engine/tests/test_ps4_core.py`.
"""
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from romm_sync_engine import libretro_systems, shadps4, sync_core  # noqa: E402
from romm_sync_engine.sync_core import AutoSyncManager, RetroArchInterface  # noqa: E402
from romm_sync_engine.unit_channels import Ps4Unit  # noqa: E402
from test_ps4_saves import TITLE, WORLD, game, save, write  # noqa: E402

FLATPAK = f'flatpak:{shadps4.APP_ID}'


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.standalone, self.pins, self.downloads, self.up = '', {}, True, False
        for p in (patch.dict(os.environ, {'HOME': tmp.name}),
                  patch.object(shadps4, 'is_running', side_effect=lambda: self.up),
                  patch.object(sync_core, 'cache_dir', return_value=self.home / 'cache'),
                  patch.object(sync_core, 'find_standalone_executable', side_effect=(
                      lambda key, *a: self.standalone if key == shadps4.KEY else ''))):
            p.start()
            self.addCleanup(p.stop)
        self.cores, self.system = self.home / 'cores', self.home / 'system'
        self.cores.mkdir()
        ra = self.ra = RetroArchInterface.__new__(RetroArchInterface)
        ra.cores_dir, ra.retroarch_executable = self.cores, '/usr/bin/retroarch'
        ra.settings = type('S', (), {'get': lambda _, s, k, d='': d})()
        ra.save_dirs = {'saves': str(self.home / 'saves')}
        ra.bios_manager = type('B', (), {'system_dir': self.system})()
        ra.get_core_override = lambda slug: self.pins.get(slug, '')
        ra.core_download_support = lambda: {'available': self.downloads}
        ra.find_retroarch_config_dir = lambda: self.home / 'ra'
        ra.get_retroarch_config_setting = lambda key, default='': default
        ra.add_core_system_files = lambda core: None
        ra._launch_overlay_config = lambda *a, **k: None
        ra._retrodeck_core_map_cache = {}
        ra.platform_core_map = {}
        self.game = self.home / 'roms/ps4/Game'
        game(self.game)

    def core(self):
        write(self.cores / 'shadps4_libretro.so', b'x')

    def launch(self, rom=None, core='shadps4'):
        return self.ra.build_launch_command(
            str(rom or self.game), 'PlayStation 4', core, platform_slug='ps4')


class WhichRuns(Base):
    def key(self):
        entry = next(e for e in self.ra.standalone_emulators_status()
                     if e['key'] == shadps4.KEY)
        status = self.ra.standalone_emulator_status('PlayStation 4', 'ps4')
        self.assertEqual(entry['active'], bool(status))
        return status and ('shadps4' if status['installed'] else 'missing')

    def test_standalone_first_then_the_core(self):
        self.assertFalse(self.key())             # neither: the core is offered
        self.downloads = False
        self.assertEqual(self.key(), 'missing')  # RetroDECK, which has no such core
        self.core()
        self.assertFalse(self.key())
        self.assertTrue(self.ra.ps4_on_core())
        self.standalone = FLATPAK
        self.assertEqual(self.key(), 'shadps4')
        self.assertFalse(self.ra.ps4_on_core())
        for slug in ('ps4', 'ps4--1'):
            self.pins = {slug: 'shadps4'}
            self.assertFalse(self.key())
            self.assertTrue(self.ra.ps4_on_core())
        self.assertFalse(self.ra.wiiu_on_core())     # each for itself

    def test_the_picker_and_the_guess(self):
        ra = self.ra
        ra._retrodeck_core_map = lambda: {}
        ra.installed_cores_for_platform = lambda name, slug, cores: list(cores)
        ra.downloadable_cores_for_platform = lambda *a: []
        self.core()
        for name in ('PlayStation 4', 'Sony PlayStation 4'):
            self.assertEqual(ra.suggest_core_for_platform(name, platform_slug='ps4')[0], 'shadps4')
        info = lambda: ra.describe_core_resolution('PlayStation 4', 'ps4')
        self.assertEqual(info()['standalone_default'], '')
        self.standalone = FLATPAK
        self.assertEqual(info()['standalone_default'], 'shadPS4')
        self.assertEqual(libretro_systems.LIBRETRO_DB_BY_FOLDER['ps4'], ['Sony - PlayStation 4'])


class Launch(Base):
    def test_the_core_gets_the_eboot_and_its_folders(self):
        self.core()
        cmd, err = self.launch()
        self.assertIsNone(err)
        self.assertIn(str(self.cores / 'shadps4_libretro.so'), cmd)
        self.assertIn(str(self.game / 'eboot.bin'), cmd)
        self.assertTrue((self.system / 'shadPS4/home/1000/savedata').is_dir())

    def test_the_guessed_core_too(self):
        self.core()
        cmd, err = self.launch(core=None)
        self.assertIsNone(err)
        self.assertIn(str(self.cores / 'shadps4_libretro.so'), cmd)

    def test_its_endless_log_is_not_kept(self):
        self.core()
        proc = MagicMock(pid=1, returncode=0)
        proc.poll.return_value = 0
        self.ra.standalone_emulator_status = lambda *a: {}
        self.ra._host_subprocess_env = dict
        self.ra._focus_window_after_launch = lambda *a, **k: None
        for core, kept in (('shadps4', subprocess.DEVNULL), ('other', subprocess.PIPE)):
            self.ra.build_launch_command = lambda *a, c=core, **k: (
                ['retroarch', '-L', f'/cores/{c}_libretro.so', 'x'], None)
            with patch('subprocess.Popen', return_value=proc) as popen, \
                    patch.object(sync_core.proc_watch, 'expect_launch'):
                self.ra.launch_game(self.game, 'PlayStation 4', core, platform_slug='ps4')
            self.assertEqual(popen.call_args[1]['stdout'], kept)

    @unittest.skipUnless((Path(sync_core.__file__).parent / 'emulator_config/retroarch.py').is_file(),
                         'This branch predates emulator language configuration')
    def test_the_game_language_reaches_it(self):
        from romm_sync_engine.emulator_config.retroarch import CORES
        core = CORES['shadps4']
        self.assertEqual((core.folder, core.option), ('shadPS4', 'shadps4_console_language'))
        self.assertEqual(core.languages['en'][0], '1')

    def test_what_it_can_not_open(self):
        self.core()
        for name, said in (('Game.zar', shadps4.ZAR_MESSAGE), ('Game.pkg', shadps4.PKG_MESSAGE)):
            self.assertEqual(self.launch(write_(self.home / 'roms/ps4' / name)), (None, said))


def write_(path):
    write(path, b'x')
    return path


class Saves(Base):
    def setUp(self):
        super().setUp()
        self.core()
        m = self.m = AutoSyncManager.__new__(AutoSyncManager)
        m.retroarch, m.settings = self.ra, self.ra.settings
        m.get_games = lambda: [{'rom_id': 7, 'platform_slug': 'ps4', 'is_downloaded': True,
                                'local_path': str(self.game)}]
        m.log = lambda *a, **k: None
        self.running = False
        m.is_retroarch_running = lambda: self.running
        self.saves = self.system / 'shadPS4/home/1000/savedata' / TITLE
        self.unit = Ps4Unit.__new__(Ps4Unit)
        self.unit.m, self.unit.rom_id = m, 7

    def test_out_and_back(self):
        save(self.saves, WORLD, b'progress')
        [row] = self.m._folder_inventory_entries()
        with zipfile.ZipFile(row['_path']) as z:
            self.assertEqual(z.read(f'{TITLE}/{WORLD}/db/1.ldb'), b'progress')
            data = Path(row['_path']).read_bytes()
        save(self.saves, WORLD, b'older')
        self.m._stage_save = lambda op, staged, *a: bool(staged.write_bytes(data))
        op = {'rom_id': 7, 'file_name': 'autosave.zip'}
        self.running = True                      # the core has it open
        self.assertEqual(self.m._folder_inventory_entries(), [])
        self.assertFalse(self.m._restore_folder_save(op, None, None))
        self.assertEqual((self.saves / WORLD / 'db/1.ldb').read_bytes(), b'older')
        self.running = False
        self.assertTrue(self.m._restore_folder_save(op, None, None))
        self.assertEqual((self.saves / WORLD / 'db/1.ldb').read_bytes(), b'progress')

    def test_each_has_its_own_folder(self):
        self.assertEqual(self.m._shadps4_data_dir(), self.system / 'shadPS4')
        self.standalone = FLATPAK
        self.running = True                      # some other game in RetroArch
        self.assertEqual(self.m._shadps4_data_dir(), shadps4.data_dir(FLATPAK))
        self.assertIsNone(self.m._ps4_busy())
        self.up = True
        self.assertEqual(self.m._ps4_busy(), 'shadPS4')

    def test_a_zip_packed_last_is_the_same_emulators(self):
        save(self.saves, WORLD, b'on the core')
        [mine] = self.m._folder_inventory_entries()
        self.standalone = FLATPAK
        save(shadps4.data_dir(FLATPAK) / 'home/1000/savedata' / TITLE, WORLD, b'standalone')
        [other] = self.m._folder_inventory_entries()
        self.assertNotEqual(mine['_path'], other['_path'])
        for on_core, base, row in ((True, self.system / 'shadPS4', mine),
                                   (False, shadps4.data_dir(FLATPAK), other)):
            with patch.object(shadps4, 'mend', return_value=[]) as mend:
                self.ra._prepare_shadps4(base, self.game, on_core)
            self.assertEqual(str(mend.call_args[0][2]), row['_path'])

    def test_who_wrote_it(self):
        self.ra.core_library_id = lambda core: None
        self.assertEqual(self.unit.stamp(), ('retroarch', 'shadps4'))
        self.assertEqual(self.unit.place(), 'retroarch')
        self.standalone = FLATPAK
        self.assertEqual(self.unit.stamp(), ('shadps4', None))
        self.assertEqual(self.unit.place(), 'shadps4')


if __name__ == '__main__':
    unittest.main(verbosity=1)
