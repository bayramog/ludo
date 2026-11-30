"""Play-context, inventory, and save-policy helpers for a RetroBat root."""
import os
import threading
import time
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import retrobat as R
from romm_sync_engine import retrobat_play as P


SYSTEMS = """<?xml version="1.0"?>
<systemList>
  <system>
    <name>gb</name>
    <path>~\\..\\roms\\gb</path>
    <hardware>portable</hardware>
    <emulators>
      <emulator name="libretro"><cores><core>gambatte</core><core>sameboy</core></cores></emulator>
    </emulators>
  </system>
  <system>
    <name>snes</name>
    <path>~\\..\\roms\\snes</path>
    <hardware>console</hardware>
    <emulators>
      <emulator name="libretro"><cores><core>snes9x</core><core>bsnes</core></cores></emulator>
      <emulator name="snes9x"><cores></cores></emulator>
    </emulators>
  </system>
  <system>
    <name>switch</name>
    <path>~\\..\\roms\\switch</path>
    <hardware>console</hardware>
    <emulators>
      <emulator name="libretro"><cores><core>yuzu</core></cores></emulator>
      <emulator name="eden"><cores></cores></emulator>
    </emulators>
  </system>
  <system>
    <name>gamecube</name>
    <path>~\\..\\roms\\gamecube</path>
    <hardware>console</hardware>
    <emulators>
      <emulator name="dolphin"><cores></cores></emulator>
    </emulators>
  </system>
</systemList>
"""


class RetroBatPlayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='.retrobat-play-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'RetroBat'
        home = self.root / 'emulationstation'
        settings = home / '.emulationstation'
        settings.mkdir(parents=True)
        (home / 'emulatorLauncher.cfg').write_text(
            'home=.\\.emulationstation\nbios=.\\..\\bios\nsaves=.\\..\\saves\n'
            'screenshots=.\\..\\screenshots\n', encoding='utf-8')
        (home / 'emulatorLauncher.exe').write_bytes(b'MZ')
        (settings / 'es_systems.cfg').write_text(SYSTEMS, encoding='utf-8')
        (settings / 'es_settings.cfg').write_text(
            '<?xml version="1.0"?><config>\n'
            '<string name="switch.emulator" value="eden"/>\n'
            '</config>\n', encoding='utf-8')
        for name in ('roms', 'saves', 'bios', 'screenshots', 'emulators', 'system'):
            (self.root / name).mkdir()
        (self.root / 'system' / 'version.info').write_text('8.4.0', encoding='utf-8')
        for emu in ('retroarch', 'eden', 'snes9x'):
            folder = self.root / 'emulators' / emu
            folder.mkdir()
            (folder / f'{emu}.exe').write_bytes(b'MZ')
        # Dolphin is listed in es_systems but not installed.
        for system in ('gb', 'snes', 'switch', 'gamecube'):
            (self.root / 'roms' / system).mkdir()
            (self.root / 'saves' / system).mkdir()
        self.gb = self.root / 'roms' / 'gb' / 'Tetris.gb'
        self.gb.write_bytes(b'ROM')
        self.snes = self.root / 'roms' / 'snes' / 'Game.sfc'
        self.snes.write_bytes(b'ROM')
        self.switch = self.root / 'roms' / 'switch' / 'Game.nsp'
        self.switch.write_bytes(b'ROM')
        self.gc = self.root / 'roms' / 'gamecube' / 'Game.iso'
        self.gc.write_bytes(b'ROM')
        self.inst = R.inspect_installation(self.root)

    def test_discover_root_from_library_paths_without_env(self):
        found = P.discover_root(
            [str(self.root / 'roms'), str(self.root / 'saves')],
            environ={})
        self.assertEqual(found.resolve(), self.root.resolve())
        self.assertIsNone(P.discover_root(['/tmp/elsewhere'], environ={}))

    def test_env_root_wins_when_valid(self):
        found = P.discover_root(['/tmp/elsewhere'], environ={
            'LUDO_RETROBAT_ROOT': str(self.root)})
        self.assertEqual(found.resolve(), self.root.resolve())

    def test_play_defaults_to_first_es_systems_emulator_and_core(self):
        ctx = P.build_launch_context(
            self.inst, self.snes, 'snes',
            gameinfo_dir=Path(self.temp.name) / 'info')
        self.assertEqual(ctx.system, 'snes')
        self.assertEqual(ctx.emulator, 'libretro')
        self.assertEqual(ctx.core, 'snes9x')
        self.assertEqual(Path(ctx.rom).resolve(), self.snes.resolve())
        info = Path(ctx.gameinfo)
        self.assertTrue(info.is_file())
        self.assertFalse(str(info).startswith(str(self.root)))
        xml = ET.parse(info).getroot()
        self.assertEqual(len(xml.findall('game')), 1)
        self.assertEqual(Path(xml.find('game/path').text).resolve(), self.snes.resolve())

    def test_es_settings_per_system_override_selects_eden_without_a_core(self):
        ctx = P.build_launch_context(
            self.inst, self.switch, 'switch',
            gameinfo_dir=Path(self.temp.name) / 'info')
        self.assertEqual(ctx.emulator, 'eden')
        self.assertEqual(ctx.core, '')

    def test_inventory_marks_installed_and_missing_emulators(self):
        status = P.inventory(self.inst)
        self.assertTrue(status['launcher'])
        self.assertEqual(status['version'], '8.4.0')
        playable = {s['name']: s['playable'] for s in status['systems']}
        self.assertTrue(playable['gb'])
        self.assertTrue(playable['snes'])
        self.assertTrue(playable['switch'])
        self.assertFalse(playable['gamecube'])
        self.assertIn('eden', status['emulators_installed'])
        self.assertIn('dolphin', status['emulators_missing'])
        self.assertTrue(P.system_is_playable(status, slug='gb'))
        self.assertIs(P.system_is_playable(status, system='gamecube'), False)
        self.assertIsNone(P.system_is_playable(status, slug='nope'))

    def test_save_policy_keeps_simple_files_and_blocks_shared_containers(self):
        self.assertEqual(P.save_sync_policy('gb', 'libretro'), 'simple-files')
        self.assertEqual(P.save_sync_policy('snes', 'snes9x'), 'simple-files')
        self.assertEqual(P.save_sync_policy('gamecube', 'dolphin'), 'shared-container')
        self.assertEqual(P.save_sync_policy('switch', 'eden'), 'shared-container')
        self.assertEqual(P.save_sync_policy('ps2', 'pcsx2'), 'shared-container')
        self.assertEqual(P.save_sync_policy('msx1', 'openmsx'), 'unknown')
        saves = Path(self.inst.paths['saves'])
        self.assertTrue(P.should_skip_save_scan(saves / 'gamecube', saves))
        self.assertTrue(P.should_skip_save_scan(saves / 'switch', saves))
        self.assertFalse(P.should_skip_save_scan(saves / 'gb', saves))
        (saves / 'mame').mkdir(exist_ok=True)
        self.assertTrue(P.should_skip_save_scan(saves / 'mame', saves))
        self.assertEqual(P.simple_save_dir(self.inst, 'gb'), saves / 'gb')

    def test_apply_save_roots_watches_only_simple_file_systems(self):
        (Path(self.inst.paths['saves']) / 'mame').mkdir(exist_ok=True)
        class Interface:
            pass
        iface = Interface()
        P.apply_save_roots(iface, self.inst)
        names = {path.name for path in iface._save_watch_dirs}
        self.assertEqual(names, {'gb', 'snes'})
        self.assertEqual(iface._retrobat_saves_root, Path(self.inst.paths['saves']))

    def test_get_save_files_does_not_descend_into_skipped_trees(self):
        saves = Path(self.inst.paths['saves'])
        (saves / 'mame' / 'nvram').mkdir(parents=True, exist_ok=True)
        (saves / 'mame' / 'nvram' / 'deep.srm').write_bytes(b'NO')
        (saves / 'gb' / 'Tetris.srm').write_bytes(b'SAVE')
        from romm_sync_engine.sync_core import RetroArchInterface
        iface = RetroArchInterface.__new__(RetroArchInterface)
        iface.save_dirs = {}
        iface._effective_save_roots = {}
        P.apply_save_roots(iface, self.inst)
        walked = []
        original = iface._save_scan_dirs.__func__
        def wrapped(cls, root, *args, **kwargs):
            walked.append(Path(root))
            return original(cls, root, *args, **kwargs)
        iface._save_scan_dirs = wrapped.__get__(iface, RetroArchInterface)
        files = iface.get_save_files() or {}
        names = [entry['name'] for entry in files.get('saves', [])]
        self.assertIn('Tetris.srm', names)
        self.assertNotIn('deep.srm', names)
        self.assertTrue(any(path.name == 'gb' or 'gb' in path.parts for path in walked))
        self.assertFalse(any('mame' in path.parts for path in walked))

    def test_inventory_reads_es_settings_once_per_build(self):
        calls = {'n': 0}
        original = R._settings
        def wrapped(path):
            calls['n'] += 1
            return original(path)
        with mock.patch.object(R, '_settings', wrapped):
            P._INVENTORY_CACHE.clear()
            P._INVENTORY_BY_ROOT.clear()
            P.inventory(self.inst, refresh=True)
            P.inventory(self.inst, refresh=True)
        self.assertEqual(calls['n'], 2)

    def test_inventory_single_flight_and_lock_released_during_build(self):
        started = threading.Event()
        release = threading.Event()
        calls = {'n': 0}
        original = P._inventory_uncached

        def slow(installation, key):
            calls['n'] += 1
            started.set()
            release.wait(timeout=5)
            return original(installation, key)

        P._INVENTORY_CACHE.clear()
        P._INVENTORY_BY_ROOT.clear()
        P._INVENTORY_FLIGHT = None
        results = []
        errors = []

        def worker():
            try:
                results.append(P.inventory(self.inst))
            except Exception as exc:
                errors.append(exc)

        with mock.patch.object(P, '_inventory_uncached', slow):
            threads = [threading.Thread(target=worker) for _ in range(3)]
            for thread in threads:
                thread.start()
            self.assertTrue(started.wait(2))
            time.sleep(0.05)
            self.assertEqual(calls['n'], 1)
            self.assertTrue(P._INVENTORY_LOCK.acquire(timeout=0.2))
            P._INVENTORY_LOCK.release()
            release.set()
            for thread in threads:
                thread.join(5)
                self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(len(results), 3)
        self.assertTrue(all(row['launcher'] for row in results))

    def test_inventory_waiter_times_out_without_a_second_build(self):
        started = threading.Event()
        release = threading.Event()
        calls = {'n': 0}

        def hung(installation, key):
            calls['n'] += 1
            started.set()
            release.wait(timeout=5)
            return {'root': str(installation.root), 'launcher': True,
                    'systems': [], 'emulators_installed': []}

        P._INVENTORY_CACHE.clear()
        P._INVENTORY_BY_ROOT.clear()
        P._INVENTORY_FLIGHT = None

        def owner():
            try:
                P.inventory(self.inst)
            except Exception:
                pass

        with mock.patch.object(P, '_inventory_uncached', hung):
            thread = threading.Thread(target=owner)
            thread.start()
            self.assertTrue(started.wait(2))
            t0 = time.perf_counter()
            with self.assertRaises(TimeoutError):
                P.inventory(self.inst, timeout=0.2)
            self.assertLess(time.perf_counter() - t0, 1.0)
            self.assertEqual(calls['n'], 1)
            release.set()
            thread.join(5)

    def test_should_skip_save_scan_does_not_resolve(self):
        saves = Path(self.inst.paths['saves'])
        calls = {'n': 0}
        original = Path.resolve

        def wrapped(self, *args, **kwargs):
            calls['n'] += 1
            return original(self, *args, **kwargs)

        with mock.patch.object(Path, 'resolve', wrapped):
            self.assertTrue(P.should_skip_save_scan(saves / 'gamecube', saves))
            self.assertFalse(P.should_skip_save_scan(saves / 'gb', saves))
            self.assertTrue(P.should_skip_save_scan(saves / 'mame', saves))
        self.assertEqual(calls['n'], 0)

    def test_save_scan_cache_is_shared_until_invalidated(self):
        from romm_sync_engine.sync_core import RetroArchInterface
        iface = RetroArchInterface.__new__(RetroArchInterface)
        iface.save_dirs = {}
        iface._effective_save_roots = {}
        P.apply_save_roots(iface, self.inst)
        (Path(self.inst.paths['saves']) / 'gb' / 'Tetris.srm').write_bytes(b'SAVE')
        first = iface.get_save_files_cached()
        names = [e['name'] for e in first.get('saves', [])]
        self.assertIn('Tetris.srm', names)
        (Path(self.inst.paths['saves']) / 'gb' / 'Other.srm').write_bytes(b'SAVE')
        cached = iface.get_save_files_cached()
        cached_names = [e['name'] for e in cached.get('saves', [])]
        self.assertNotIn('Other.srm', cached_names)
        iface.invalidate_save_files_cache()
        refreshed = iface.get_save_files_cached()
        refreshed_names = [e['name'] for e in refreshed.get('saves', [])]
        self.assertIn('Other.srm', refreshed_names)

    def test_retrobat_guid_clears_sdl_name_crc(self):
        from romm_sync_engine.retrobat_controllers import retrobat_guid_string
        # Live SDL 2.32 GUID for the Ally built-in pad includes a name CRC
        # at bytes 2-3; RetroBat/ES zero that field (es_input.cfg / -p1guid).
        live = bytes.fromhex('03001101050b00004c1b000002007200')
        self.assertEqual(retrobat_guid_string(live),
                         '03000000050b00004c1b000002007200')
        already = bytes.fromhex('03000000050b00004c1b000002007200')
        self.assertEqual(retrobat_guid_string(already), already.hex())
        with self.assertRaises(ValueError):
            retrobat_guid_string(b'short')

    def test_build_launch_context_enumerates_connected_pads(self):
        from romm_sync_engine.retrobat_launcher import Controller
        pad = Controller(
            player=1, index=0, guid='03000000050b00004c1b000002007200',
            name='ASUSTeK Computer Inc.', nbbuttons=16, nbhats=1, nbaxes=6,
            path=r'USB\VID_0B05&PID_1B4C&MI_05\7&1F2FAD3&0&0005')
        with mock.patch(
                'romm_sync_engine.retrobat_controllers.enumerate_connected_controllers',
                return_value=(pad,)) as enum:
            ctx = P.build_launch_context(
                self.inst, self.gb, 'gb',
                gameinfo_dir=Path(self.temp.name) / 'info-pads')
        enum.assert_called_once_with(self.inst)
        self.assertEqual(ctx.controllers, (pad,))
        argv = pad.argv()
        self.assertEqual(argv[argv.index('-p1guid') + 1], pad.guid)
        self.assertEqual(argv[argv.index('-p1index') + 1], '0')
        self.assertEqual(argv[argv.index('-p1name') + 1], pad.name)
        self.assertEqual(argv[argv.index('-p1path') + 1], pad.path)
        self.assertEqual(argv[argv.index('-p1nbbuttons') + 1], '16')
        self.assertEqual(argv[argv.index('-p1nbhats') + 1], '1')
        self.assertEqual(argv[argv.index('-p1nbaxes') + 1], '6')

    def test_build_launch_context_keeps_explicit_empty_controllers(self):
        with mock.patch(
                'romm_sync_engine.retrobat_controllers.enumerate_connected_controllers') as enum:
            ctx = P.build_launch_context(
                self.inst, self.gb, 'gb',
                gameinfo_dir=Path(self.temp.name) / 'info-empty',
                controllers=())
        enum.assert_not_called()
        self.assertEqual(ctx.controllers, ())

    def test_enumerate_connected_controllers_logs_when_unavailable(self):
        from romm_sync_engine.retrobat_controllers import enumerate_connected_controllers
        with self.assertLogs('romm_sync_engine.retrobat_controllers',
                             level='INFO') as logged:
            pads = enumerate_connected_controllers(self.inst)
        self.assertEqual(pads, ())
        self.assertTrue(any(
            'emulatorLauncher will get no -pN* controller pairs' in line
            for line in logged.output))




if __name__ == '__main__':
    unittest.main()
