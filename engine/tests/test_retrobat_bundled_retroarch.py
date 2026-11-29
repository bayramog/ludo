"""Bundled RetroArch under a RetroBat tree, runnable without a Windows host."""
import sys
from pathlib import Path
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import retrobat as R


class BundledRetroArchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='.retrobat-ra-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def _write_exe(self, drive: Path, folder='RetroBat') -> Path:
        exe = drive / folder / 'emulators' / 'retroarch' / 'retroarch.exe'
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b'MZ')
        return exe

    def test_bundled_exe_is_found_only_when_the_file_exists(self):
        missing = self.root / 'empty' / 'RetroBat'
        missing.mkdir(parents=True)
        self.assertIsNone(R.bundled_retroarch(missing))
        exe = self._write_exe(self.root / 'sd')
        self.assertEqual(R.bundled_retroarch(exe.parents[2]), exe)

    def test_library_paths_walk_up_to_a_retrobat_root(self):
        exe = self._write_exe(self.root / 'D')
        retrobat = exe.parents[2]
        roms = retrobat / 'roms'
        roms.mkdir()
        # Sibling BIOS/saves, empties, and a non-RetroBat path must not duplicate or leak.
        roots = R.retrobat_roots_from_paths([str(roms), str(retrobat / 'saves'),
                                             str(retrobat / 'bios'), '', None,
                                             str(self.root / 'elsewhere' / 'roms')])
        self.assertEqual(roots, [retrobat])

    def test_retrobat_spelling_of_the_folder_name_still_counts(self):
        exe = self._write_exe(self.root / 'E', folder='Retrobat')
        roots = R.retrobat_roots_from_paths([str(exe.parents[2] / 'roms')])
        self.assertEqual(roots, [exe.parents[2]])
        self.assertEqual(R.discover_bundled_retroarch(roots=[str(exe.parents[2] / 'roms')]), [exe])

    def test_discover_scans_explicit_drives_and_skips_incomplete_trees(self):
        found = self._write_exe(self.root / 'D')
        empty = self.root / 'E'
        empty.mkdir()
        (empty / 'RetroBat').mkdir()
        hits = R.discover_bundled_retroarch(drives=[self.root / 'D', empty])
        self.assertEqual(hits, [found])

    def test_discover_dedupes_library_path_and_drive_scan(self):
        exe = self._write_exe(self.root / 'D')
        hits = R.discover_bundled_retroarch(
            roots=[str(exe.parents[2] / 'roms')],
            drives=[self.root / 'D'])
        self.assertEqual(hits, [exe])

    def test_quick_probe_accepts_removable_and_skips_network(self):
        drive = Path('D:/')
        self.assertTrue(R.windows_drive_ok_for_quick_probe(drive, R.DRIVE_REMOVABLE))
        self.assertTrue(R.windows_drive_ok_for_quick_probe(drive, R.DRIVE_FIXED))
        self.assertTrue(R.windows_drive_ok_for_quick_probe(drive, R.DRIVE_RAMDISK))
        self.assertFalse(R.windows_drive_ok_for_quick_probe(drive, R.DRIVE_REMOTE))
        self.assertFalse(R.windows_drive_ok_for_quick_probe(drive, R.DRIVE_CDROM))
        # Fail open: a type we could not read must not hide an install.
        self.assertTrue(R.windows_drive_ok_for_quick_probe(drive, R.DRIVE_UNKNOWN))
        self.assertTrue(R.windows_drive_ok_for_quick_probe(drive, R.DRIVE_NO_ROOT_DIR))

    def test_windows_drives_helper_does_not_filter_on_type(self):
        # The inventory enumerator stays unfiltered; only the RetroArch probe
        # skips network/optical. This guards a regression that would hide the
        # Ally's removable D: from get_installation_setup.
        import inspect
        body = inspect.getsource(R.windows_drives)
        self.assertIn('GetLogicalDrives', body)
        self.assertNotIn('GetDriveType', body)

    def test_bundled_tree_recognition_and_core_write_guard(self):
        exe = self._write_exe(self.root / 'D')
        root = exe.parents[2]
        cores = exe.parent / 'cores'
        cores.mkdir()
        self.assertEqual(R.retrobat_root_for_bundled_exe(exe), root)
        self.assertTrue(R.path_is_in_bundled_retroarch_tree(cores, exe))
        self.assertTrue(R.path_is_in_bundled_retroarch_tree(root, exe))
        self.assertFalse(R.path_is_in_bundled_retroarch_tree(self.root / 'AppData' / 'RetroArch' / 'cores', exe))
        self.assertFalse(R.path_is_in_bundled_retroarch_tree(cores, None))
        self.assertIsNone(R.retrobat_root_for_bundled_exe(self.root / 'RetroArch' / 'retroarch.exe'))


if __name__ == '__main__':
    unittest.main()
