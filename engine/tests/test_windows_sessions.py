"""Windows launch, handoff, session recovery and the final save boundary."""
from pathlib import Path
import subprocess
import sys
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import play_sessions, sync_core, windows_emulators  # noqa: E402


def process(pid, name, created, exe=None):
    return SimpleNamespace(info=dict(pid=pid, name=name, exe=exe, create_time=created))


class WindowsSessions(unittest.TestCase):
    def setUp(self):
        self.settings = Mock()
        self.settings.get.side_effect = lambda section, key, default='': (
            r'D:\Games\Custom.exe' if key == 'eden_path' else default)
        self.watch = windows_emulators.WindowsProcWatch(self.settings)

    def poll(self, now, *processes):
        with patch('psutil.process_iter', return_value=processes) as scan, \
                patch('time.monotonic', return_value=now):
            result = self.watch.poll()
            scan.assert_called_once()
            return result

    def test_handoff_last_instance_and_reused_pid(self):
        first = process(10, 'Custom.exe', 1, r'd:\Games\Custom.exe')
        replacement = process(11, 'EDEN.EXE', 2)
        other = process(10, 'other.exe', 3)
        self.assertTrue(self.poll(0, first)['eden'])
        self.assertEqual(self.watch.identity, ['eden', 10, 1])
        self.assertTrue(self.poll(1, other)['eden'])
        self.assertTrue(self.poll(2, replacement)['eden'])
        self.assertEqual(self.watch.identity, ['eden', 11, 2])
        self.assertTrue(self.poll(3, first, replacement)['eden'])
        self.assertIsNone(self.watch.identity)
        self.assertTrue(self.poll(4, replacement)['eden'])
        self.assertTrue(self.poll(5)['eden'])
        self.assertFalse(self.poll(6, other)['eden'])
        self.assertIsNone(self.watch.identity)

    def test_real_executables_and_partial_visibility(self):
        up = self.poll(0, process(1, 'shadPS4QtLauncher.exe', 123),
                       process(2, 'CUSTOM.exe', 3, r'E:\Games\Custom.exe'),
                       process(3, 'Dolphin.exe', 4), process(4, 'PPSSPPWindows64.exe', None),
                       process(5, 'ryubing.exe', 5), process(6, 'xenia_canary_netplay.exe', 8))
        self.assertEqual({k for k, v in up.items() if v},
                         {'dolphin', 'ppsspp', 'ryujinx', 'xenia'})
        self.assertIsNone(self.watch.identity)
        self.assertTrue(self.poll(8, process(13, 'Eden.exe', None))['eden'])
        self.assertIsNone(self.watch.identity)

    def test_switch_handoff_guards_both_directions(self):
        manager = sync_core.AutoSyncManager.__new__(sync_core.AutoSyncManager)
        manager._proc_watch = self.watch
        manager.settings = self.settings
        manager.get_games = lambda: []
        manager.log = Mock()
        manager._stage_save = Mock(side_effect=AssertionError('download during handoff'))
        manager._eden_data_override = Mock(side_effect=AssertionError('opened active save'))
        self.poll(0, process(10, 'eden.exe', 1))
        self.poll(1)
        with patch.object(sync_core, 'IS_WINDOWS', True), \
                patch.object(sync_core.switch_emulators, 'active', return_value='eden'), \
                patch.object(sync_core.switch_emulators, 'name', return_value='Eden'), \
                patch.object(sync_core.emulator_saves, 'switch_is_running', return_value=False), \
                patch('time.monotonic', return_value=1.25):
            self.assertTrue(manager._switch_handoff())
            self.assertEqual(manager._eden_inventory_entries(), [])
            self.assertFalse(manager._restore_standalone_save(
                {'file_name': '0100152000022000.zip'}, 'device', 'session'))
            manager._stage_save.assert_not_called()
            manager._eden_data_override.assert_not_called()
            self.poll(3)
            self.assertFalse(manager._switch_handoff())

    def test_monitor_triggers_once_after_last_replacement_exits(self):
        manager = sync_core.AutoSyncManager.__new__(sync_core.AutoSyncManager)
        manager.should_stop = threading.Event()
        manager.log = Mock()
        manager.play_sessions = Mock()
        manager.trigger_session_save_sync = Mock()
        manager._start_sync_thread = lambda target, name: target()
        manager.game_running = False
        eden = process(10, 'eden.exe', 1)
        replacement = process(11, 'eden.exe', 2)
        samples = iter([(eden,), (), (replacement,), (eden, replacement),
                        (replacement,), (), (), ()])
        now = [0]

        def scan():
            processes = next(samples, ())
            now[0] += 1
            if now[0] == 8:
                manager.should_stop.set()
            return self.poll(now[0], *processes)

        manager._proc_watch = SimpleNamespace(poll=scan, next_interval=lambda _: 1)
        with patch('time.sleep'), patch.object(sync_core._events, 'publish'):
            manager.start_retroarch_monitoring()
        manager.trigger_session_save_sync.assert_called_once_with('Eden closed')
        self.assertFalse(manager.game_running)
        self.assertEqual([c.args[0] for c in manager.play_sessions.observe.call_args_list],
                         [True] * 6 + [False] * 2)

    def test_restart_does_not_resume_an_unrelated_game(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as temp:
            now = [200]
            def open_sessions():
                return play_sessions.PlaySessions(
                    Path(temp) / 'sessions.json', lambda: None, lambda: None,
                    clock=lambda: now[0], process_fn=lambda: self.watch.identity)

            with patch.object(play_sessions, 'boot_id', return_value=None):
                self.poll(1, process(20, 'eden.exe', 12))
                one = open_sessions()
                one.launched(42)
                one.observe(True)
                self.assertEqual(one.tracker.playing, 42)
                now[0] += 60
                two = open_sessions()
                two.observe(True)
                self.assertEqual(two.tracker.playing, 42)
                self.poll(2, process(20, 'eden.exe', 99))
                three = open_sessions()
                three.observe(True)
                self.assertIsNone(three.tracker.playing)

    def test_launch_is_explicit_and_does_not_retry_inside_job(self):
        ra = sync_core.RetroArchInterface.__new__(sync_core.RetroArchInterface)
        ra.retroarch_executable = 'RetroArch.exe'
        ra._standalone_for_launch = lambda *_: None
        ra.build_launch_command = lambda *a, **k: (['RetroArch.exe', 'game.rom'], None)
        ra._host_subprocess_env = lambda: {}
        with patch.object(sync_core, 'IS_WINDOWS', True), \
                patch.object(subprocess, 'CREATE_BREAKAWAY_FROM_JOB', 0x01000000, create=True), \
                patch.object(subprocess, 'DETACHED_PROCESS', 8, create=True), \
                patch.object(subprocess, 'Popen', side_effect=PermissionError('job refused')) as start:
            ra.independent_emulator = True
            ok, message = ra.launch_game(Path('game.rom'))
            self.assertFalse(ok)
            self.assertIn('job refused', message)
            start.assert_called_once()
            options = start.call_args.kwargs
            self.assertEqual(options['creationflags'], 0x01000008)
            for stream in ('stdin', 'stdout', 'stderr'):
                self.assertEqual(options[stream], subprocess.DEVNULL)
            ra.independent_emulator = False
            ra.launch_game(Path('game.rom'))
            self.assertNotIn('creationflags', start.call_args.kwargs)

    def test_exit_waits_for_busy_session_but_ordinary_trigger_coalesces(self):
        manager = sync_core.AutoSyncManager.__new__(sync_core.AutoSyncManager)
        manager.romm_client = SimpleNamespace(authenticated=True)
        manager.should_stop = threading.Event()
        manager.session_epoch = 0
        manager._session_sync_lock = threading.Lock()
        manager.log = Mock()
        manager.refresh_save_dirs = Mock()
        manager.flush_pending_states = Mock()
        manager.run_negotiated_save_sync = Mock(return_value={'session_id': 1})
        workers = []

        def start(fn, **kw):
            workers.append(threading.Thread(target=fn, daemon=True))
            workers[-1].start()

        manager._start_sync_thread = start
        with patch.object(sync_core, 'IS_WINDOWS', True):
            with manager._session_sync_lock:
                manager.trigger_session_save_sync('connect')
                workers[0].join(2)
                self.assertFalse(workers[0].is_alive())
                manager.trigger_session_save_sync('Eden closed')
                self.assertTrue(workers[1].is_alive())
                manager.run_negotiated_save_sync.assert_not_called()
            workers[1].join(2)
        manager.run_negotiated_save_sync.assert_called_once_with(trigger='Eden closed')
        self.assertEqual(manager.exit_sync, {'epoch': 1, 'ok': True})


if __name__ == '__main__':
    unittest.main()
