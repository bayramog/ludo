"""emulator_status() cache, path-key invalidation, and time-boxed probes."""
import sys
import time
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine.sync_core import RetroArchInterface, STANDALONE_EMULATORS


class EmulatorStatusCacheTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='.emu-status-')
        self.addCleanup(self.temp.cleanup)
        self._core_calls = 0
        with patch.object(RetroArchInterface, '_resolve_installation', lambda self: None):
            self.ra = RetroArchInterface()
        root = Path(self.temp.name)
        exe = root / 'retroarch'
        exe.write_text('x')
        cores = root / 'cores'
        cores.mkdir()
        self.ra.retroarch_executable = str(exe)
        self.ra.cores_dir = cores
        self.ra.save_dirs = {}
        self.ra.bios_manager = None
        self.ra.get_available_cores = self._cores
        self.ra.find_retroarch_config_dir = lambda: root
        self.ra._retroarch_cfg_value = lambda key: ''
        self.ra.stale_emulator_paths = lambda: []
        self.ra._suggested_path = lambda kind: ''
        self.ra.expected_rom_dir = lambda: ''
        self.ra.expected_save_dir = lambda: ''
        self.ra.expected_bios_dir = lambda: ''
        self.ra.core_download_support = lambda: {}
        self.ra.emulator_install_support = lambda: {}
        # Keep standalone off the uncached path for cache-count tests.
        self.ra.standalone_emulators_status = lambda **k: []

    def _cores(self):
        self._core_calls += 1
        return {'snes9x': 'snes9x_libretro'}

    def test_repeated_status_reuses_the_cached_payload(self):
        first = self.ra.emulator_status()
        second = self.ra.emulator_status()
        self.assertEqual(self._core_calls, 1)
        self.assertIs(first, second)
        self.assertTrue(first['installed'])
        self.assertEqual(first['kind'], 'native')

    def test_path_setting_change_drops_the_cache(self):
        self.ra.emulator_status()
        self.ra.settings.set('Download', 'rom_directory', str(Path(self.temp.name) / 'roms'))
        again = self.ra.emulator_status()
        self.assertEqual(self._core_calls, 2)
        self.assertTrue(again['installed'])

    def test_refresh_installation_clears_the_cache_before_rebuilding(self):
        self.ra.emulator_status()
        self.assertEqual(self._core_calls, 1)
        with patch.object(self.ra, '_resolve_installation'):
            refreshed = self.ra.refresh_installation()
        self.assertEqual(self._core_calls, 2)
        self.assertTrue(refreshed['installed'])
        # A follow-up poll must reuse the post-refresh payload.
        self.ra.emulator_status()
        self.assertEqual(self._core_calls, 2)

    def test_standalone_probes_stop_when_the_budget_expires(self):
        calls = []

        def slow(key, spec, settings=None):
            calls.append(key)
            time.sleep(0.2)
            return '/tmp/emu'

        # Restore the real scanner; setUp stubbed it for cache tests.
        del self.ra.standalone_emulators_status
        t0 = time.perf_counter()
        out = RetroArchInterface.standalone_emulators_status(
            self.ra, budget=0.05, finder=slow)
        elapsed = time.perf_counter() - t0
        self.assertEqual(len(out), len(STANDALONE_EMULATORS))
        self.assertLessEqual(len(calls), 1)
        self.assertGreaterEqual(len(calls), 1)
        self.assertEqual(sum(1 for e in out if e['installed']), 1)
        self.assertLess(elapsed, 0.5)

    def test_zero_budget_skips_every_standalone_probe(self):
        calls = []

        def must_not_run(key, spec, settings=None):
            calls.append(key)
            return '/tmp/emu'

        del self.ra.standalone_emulators_status
        t0 = time.perf_counter()
        out = RetroArchInterface.standalone_emulators_status(
            self.ra, budget=0, finder=must_not_run)
        elapsed = time.perf_counter() - t0
        self.assertEqual(calls, [])
        self.assertTrue(out)
        self.assertFalse(any(e['installed'] for e in out))
        self.assertLess(elapsed, 0.2)


if __name__ == '__main__':
    unittest.main()
