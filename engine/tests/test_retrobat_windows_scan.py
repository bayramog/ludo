"""Shallow RetroBat drive scan, runnable without a Windows host or real volume."""
import sys
from pathlib import Path
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import retrobat as R


class WindowsScanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='.retrobat-scan-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def _mkdir(self, *parts) -> Path:
        path = self.root.joinpath(*parts)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def test_well_known_and_depth_two_folders_are_found(self):
        drive = self._mkdir('D')
        root = self._mkdir('D', 'RetroBat')
        games = self._mkdir('D', 'Games', 'RetroBat')
        emu = self._mkdir('D', 'Emulation', 'RetroBat')
        other = self._mkdir('D', 'Portable', 'RetroBat')
        self._mkdir('D', 'too', 'deep', 'RetroBat')
        found, errors = R.scan_windows_retrobat_candidates([drive])
        self.assertEqual(errors, [])
        self.assertEqual(set(found), {root, games, emu, other})
        self.assertNotIn(self.root / 'D' / 'too' / 'deep' / 'RetroBat', found)

    def test_network_and_optical_drives_are_skipped(self):
        drive = self._mkdir('N')
        self._mkdir('N', 'RetroBat')

        found, errors = R.scan_windows_retrobat_candidates(
            [drive], drive_ok=lambda path: False)
        self.assertEqual(found, [])
        self.assertEqual(errors, [])

        found, errors = R.scan_windows_retrobat_candidates(
            [drive], drive_ok=lambda path: R.windows_drive_ok_for_quick_probe(path, R.DRIVE_REMOVABLE))
        self.assertEqual(found, [drive / 'RetroBat'])

    def test_budget_stops_before_a_late_folder(self):
        drive = self._mkdir('D')
        first = self._mkdir('D', 'RetroBat')
        self._mkdir('D', 'Games', 'RetroBat')
        clock_state = {'t': 0.0}

        def clock():
            return clock_state['t']

        real_isdir = lambda path: Path(path).is_dir()

        def isdir(path):
            # Expire only once the first root has already been accepted, so a
            # slow later probe cannot add Games/RetroBat after the budget.
            if Path(path) != first:
                clock_state['t'] = 99.0
            return real_isdir(path)

        found, errors = R.scan_windows_retrobat_candidates(
            [drive], budget=2.5, clock=clock, isdir=isdir)
        self.assertEqual(errors, [])
        self.assertEqual(found, [first])

    def test_path_hint_is_included_and_deduped(self):
        hidden = self._mkdir('opt', 'RetroBat')
        (hidden / 'RetroBat.exe').write_bytes(b'MZ')
        drive = self._mkdir('D')
        also = self._mkdir('D', 'RetroBat')
        env = {'PATH': str(hidden)}
        hints = R.windows_installation_hints(environ=env)
        self.assertEqual(hints, [hidden])
        found, errors = R.scan_windows_retrobat_candidates(
            [drive], hints=hints + [also, hidden])
        self.assertEqual(errors, [])
        self.assertEqual(found, [hidden, also])

    def test_listdir_errors_do_not_hide_the_standard_root(self):
        drive = self._mkdir('D')
        root = self._mkdir('D', 'RetroBat')

        def boom(path):
            raise OSError('hung volume')

        found, errors = R.scan_windows_retrobat_candidates([drive], listdir=boom)
        self.assertEqual(found, [root])
        self.assertEqual(errors, [])


if __name__ == '__main__':
    unittest.main()
