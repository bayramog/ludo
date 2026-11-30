"""Windows runtime probes, without depending on the host OS or real emulators."""
import ctypes
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import psutil
from romm_sync_engine import emulator_saves as emu, play_sessions as sessions


class WindowsLifecycle(unittest.TestCase):
    def test_external_emulators_are_exact_case_insensitive_live_names(self):
        procs = [SimpleNamespace(info={'pid': pid, 'name': name, 'status': status})
                 for pid, name, status in [
                     (11, 'EDEN.EXE', 'running'), (12, 'Cemu.exe', 'sleeping'),
                     (13, 'eden-helper.exe', 'running'), (14, None, 'running'),
                     (15, 'eden.exe', psutil.STATUS_ZOMBIE)]]
        with patch.object(emu, 'os', SimpleNamespace(name='nt', getpid=lambda: -1)), \
                patch.object(psutil, 'process_iter', return_value=procs), \
                patch('os.kill') as kill:
            self.assertEqual(emu.eden_pids(), [11])
            self.assertTrue(emu.cemu_is_running())
            self.assertFalse(emu.close_eden())
            kill.assert_not_called()

    def test_windows_suspend_clock_counts_sleep_not_awake_time(self):
        total, awake = [500_000_000], [400_000_000]

        def read_total(pointer):
            pointer._obj.value = total[0]

        def read_awake(pointer):
            pointer._obj.value = awake[0]
            return 1

        kernel = SimpleNamespace(QueryInterruptTime=Mock(side_effect=read_total),
                                 QueryUnbiasedInterruptTime=Mock(side_effect=read_awake))
        with patch.object(sessions, 'os', SimpleNamespace(name='nt')), \
                patch.object(ctypes, 'WinDLL', return_value=kernel, create=True):
            self.assertEqual(sessions.suspended_seconds(), 10)
            total[0] += 50_000_000
            awake[0] += 50_000_000
            self.assertEqual(sessions.suspended_seconds(), 10)
            total[0] += 300_000_000
            self.assertEqual(sessions.suspended_seconds(), 40)
            kernel.QueryUnbiasedInterruptTime.return_value = 0
            kernel.QueryUnbiasedInterruptTime.side_effect = None
            with patch.object(ctypes, 'get_last_error', return_value=5, create=True), \
                    self.assertLogs(level='WARNING'):
                self.assertIsNone(sessions.suspended_seconds())

    def test_boot_guid_is_stable_and_failed_probe_is_explicit(self):
        identity = uuid.UUID('01234567-89ab-cdef-0123-456789abcdef')

        def query(_kind, pointer, _size, _length):
            pointer._obj.guid[:] = identity.bytes_le
            return 0

        native = SimpleNamespace(NtQuerySystemInformation=Mock(side_effect=query))
        with patch.object(sessions, 'os', SimpleNamespace(name='nt')), \
                patch.object(ctypes, 'WinDLL', return_value=native, create=True):
            self.assertEqual(sessions.boot_id(), str(identity))
            self.assertEqual(sessions.boot_id(), str(identity))
            native.NtQuerySystemInformation.side_effect = None
            native.NtQuerySystemInformation.return_value = -1
            with self.assertLogs(level='WARNING'):
                self.assertIsNone(sessions.boot_id())

    def test_session_recovery_subtracts_windows_sleep_and_rejects_another_boot(self):
        now = [1000]
        total, awake = [500_000_000], [400_000_000]
        identity = [uuid.UUID('01234567-89ab-cdef-0123-456789abcdef')]

        def read_total(pointer):
            pointer._obj.value = total[0]

        def read_awake(pointer):
            pointer._obj.value = awake[0]
            return 1

        def query(_kind, pointer, _size, _length):
            pointer._obj.guid[:] = identity[0].bytes_le
            return 0

        native = SimpleNamespace(QueryInterruptTime=Mock(side_effect=read_total),
                                 QueryUnbiasedInterruptTime=Mock(side_effect=read_awake),
                                 NtQuerySystemInformation=Mock(side_effect=query))
        with patch.object(sessions, 'os', SimpleNamespace(name='nt')), \
                patch.object(ctypes, 'WinDLL', return_value=native, create=True):
            tracker = sessions.SessionTracker(lambda: now[0])
            tracker.launched(7)
            self.assertIsNone(tracker.observe(False))
            self.assertEqual(tracker.observe(True), ('start', 7))
            now[0] += 60
            total[0] += 600_000_000
            awake[0] += 600_000_000
            tracker.observe(True)
            saved = tracker.live_state()
            now[0] += 300
            total[0] += 3_000_000_000
            resumed = sessions.SessionTracker(lambda: now[0])
            self.assertIsNone(resumed.resume(saved, True))
            now[0] += 20
            total[0] += 200_000_000
            awake[0] += 200_000_000
            self.assertEqual(resumed.observe(False), ('end', (7, 1000, 1380, 80000)))
            identity[0] = uuid.UUID('fedcba98-7654-3210-fedc-ba9876543210')
            rebooted = sessions.SessionTracker(lambda: now[0])
            self.assertEqual(rebooted.resume(saved, True), (7, 1000, 1060, 60000))


if __name__ == '__main__':
    unittest.main()
