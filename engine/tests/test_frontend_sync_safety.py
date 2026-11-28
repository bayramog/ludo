"""Frontend boundary safety, without assuming a blocking frontend hook."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import emulator_saves, play_sessions, save_channels, sync_core
from romm_sync_engine.sync_core import AutoSyncManager, RetroArchInterface, RomMClient
from watchdog.events import FileCreatedEvent, FileMovedEvent


class FrontendSafetyTests(unittest.TestCase):
    def test_atomic_restore_notifies_watcher_only_at_destination(self):
        for kind, dest in [('saves', 'Game.srm'), ('states', 'Game.state.auto')]:
            with self.subTest(kind=kind):
                callback = Mock()
                handler = sync_core.SaveFileHandler(callback, kind)
                handler.on_created(FileCreatedEvent(dest + '.restore-part'))
                callback.assert_not_called()
                handler.on_moved(FileMovedEvent(dest + '.restore-part', dest))
                callback.assert_called_once_with(dest, kind)
                callback.reset_mock()
                handler.on_created(FileCreatedEvent(dest))
                callback.assert_called_once_with(dest, kind)

    def test_windows_suspend_clock_and_boot_identity(self):
        import ctypes
        import uuid

        guid = uuid.UUID('ed61ac60-1aa7-4fbe-a2db-4c33c15ac301')

        def total(ptr):
            ptr._obj.value = 90 * 10_000_000

        def awake(ptr):
            ptr._obj.value = 30 * 10_000_000
            return 1

        def boot(kind, ptr, size, returned):
            self.assertEqual(kind, 90)
            ptr._obj.guid[:] = guid.bytes_le
            return 0

        api = SimpleNamespace(
            kernelbase=SimpleNamespace(QueryInterruptTime=total,
                                       QueryUnbiasedInterruptTime=awake),
            kernel32=SimpleNamespace(QueryUnbiasedInterruptTime=awake),
            ntdll=SimpleNamespace(NtQuerySystemInformation=boot))

        def load(name, **kwargs):
            self.assertIn(name, ('kernelbase', 'ntdll'))
            return getattr(api, name)

        with patch.object(play_sessions, 'os', SimpleNamespace(name='nt')), patch.object(
                ctypes, 'WinDLL', side_effect=load, create=True):
            self.assertEqual(play_sessions.suspended_seconds(), 60)
            self.assertEqual(play_sessions.boot_id(), str(guid))
            api.kernelbase.QueryUnbiasedInterruptTime = lambda ptr: 0
            api.ntdll.NtQuerySystemInformation = lambda *a: -1
            with patch.object(ctypes, 'get_last_error', return_value=5, create=True), \
                    self.assertLogs(level='WARNING') as warnings:
                self.assertIsNone(play_sessions.suspended_seconds())
                self.assertIsNone(play_sessions.boot_id())
            self.assertIn('Windows suspend clock unavailable: error 5', warnings.output[0])
            self.assertIn('Windows boot identity unavailable: NTSTATUS -1', warnings.output[1])

    if sys.platform == 'win32':
        def test_native_windows_clock_apis(self):
            self.assertGreaterEqual(play_sessions.suspended_seconds(), 0)
            self.assertEqual(play_sessions.boot_id(), play_sessions.boot_id())
            self.assertIsNotNone(play_sessions.boot_id())

    def test_windows_process_names_and_renamed_core(self):
        manager = AutoSyncManager.__new__(AutoSyncManager)
        retroarch = RetroArchInterface.__new__(RetroArchInterface)
        for name, argv in [
            ('RetroArch.EXE', []),
            ('EmuThread', [r'C:\RetroBat & Games\retroarch.exe', '-L',
                           r'C:\cores\ppsspp_libretro.dll', '--appendconfig',
                           r'C:\Users\Player\ludo-launch.cfg']),
            (None, [r'C:\RetroBat\RETROARCH.EXE']),
            ('EmuThread', [r'\\server\遊び\RetroArch.EXE']),
            ('EmuThread', [r'\\?\C:\Long Path\RetroArch.EXE']),
            ('EmuThread', [r'\\?\UNC\server\share\RetroArch.EXE']),
        ]:
            with self.subTest(name=name), patch.object(sys, 'platform', 'win32'):
                proc = SimpleNamespace(info={'pid': os.getpid() + 1, 'name': name,
                                             'cmdline': argv, 'status': 'running'})
                with patch('psutil.process_iter', return_value=[proc]):
                    self.assertTrue(manager.is_retroarch_running())
                    self.assertTrue(retroarch.emulator_process_running())

    def test_windows_non_emulators_and_dead_processes(self):
        manager = AutoSyncManager.__new__(AutoSyncManager)
        retroarch = RetroArchInterface.__new__(RetroArchInterface)
        for name, argv, status in [
            ('python.exe', ['python.exe', 'retroarch-script.py'], 'running'),
            ('emulatorLauncher.exe', ['emulatorLauncher.exe', 'retroarch'], 'running'),
            ('python.exe', ['python.exe', r'C:\retroarch\inspect.py', '--verbose',
                            'core.so'], 'running'),
            ('emulatorLauncher.exe', ['emulatorLauncher.exe', '--verbose',
                                     r'C:\retroarch\game content'], 'running'),
            ('retroarch.exe', [], 'zombie'),
            (None, [], 'running'),
        ]:
            with self.subTest(name=name), patch.object(sys, 'platform', 'win32'):
                proc = SimpleNamespace(info={'pid': os.getpid() + 1, 'name': name,
                                             'cmdline': argv, 'status': status})
                with patch('psutil.process_iter', return_value=[proc]):
                    self.assertFalse(manager.is_retroarch_running())
                    self.assertFalse(retroarch.emulator_process_running())

    def test_linux_shell_arguments_do_not_defer_restores(self):
        proc = SimpleNamespace(info={
            'pid': os.getpid() + 1, 'name': 'bash', 'status': 'sleeping',
            'cmdline': ['bash', '-c', 'inspect /retroarch/content core.so']})
        with patch.object(sys, 'platform', 'linux'), patch(
                'psutil.process_iter', return_value=[proc]):
            self.assertFalse(AutoSyncManager.__new__(AutoSyncManager).is_retroarch_running())
            self.assertFalse(RetroArchInterface.__new__(RetroArchInterface).emulator_process_running())

    def test_windows_standalone_exit_detection_and_no_forced_close(self):
        procs = [
            SimpleNamespace(info={'pid': 100, 'name': 'Eden.EXE', 'status': 'running'}),
            SimpleNamespace(info={'pid': 101, 'name': 'Cemu.exe', 'status': 'sleeping'}),
            SimpleNamespace(info={'pid': 102, 'name': 'eden.exe', 'status': 'dead'}),
            SimpleNamespace(info={'pid': 103, 'name': None, 'status': 'running'}),
        ]
        with patch.object(emulator_saves, 'os', SimpleNamespace(name='nt', getpid=lambda: -1)), \
                patch('os.kill') as kill:
            with patch('psutil.process_iter', return_value=procs):
                self.assertEqual(emulator_saves.eden_pids(), [100])
                self.assertTrue(emulator_saves.cemu_is_running())
                self.assertFalse(emulator_saves.close_eden())
            with patch('psutil.process_iter', return_value=[]):
                self.assertFalse(emulator_saves.eden_is_running())
                self.assertFalse(emulator_saves.cemu_is_running())
                self.assertTrue(emulator_saves.close_eden())
            kill.assert_not_called()

    def test_active_process_defers_download_and_relocation(self):
        manager = AutoSyncManager.__new__(AutoSyncManager)
        manager.is_retroarch_running = lambda: True
        manager.log = Mock()
        manager.retroarch = Mock()
        manager.romm_client = Mock()
        self.assertIsNone(manager.download_saves_for_specific_game({'rom_id': 1}))
        self.assertEqual(manager.reconcile_game_saves({}), '')
        self.assertEqual(manager.reconcile_game_states({}), '')
        self.assertEqual(manager.retroarch.mock_calls, [])
        self.assertEqual(manager.romm_client.mock_calls, [])
        self.assertEqual(manager.log.call_count, 3)
        manager.download_enabled = True
        manager.download_saves_for_specific_game = Mock()
        manager.sync_before_launch({'rom_id': 1, 'name': 'Game'})
        manager.download_saves_for_specific_game.assert_not_called()
        messages = [call.args[0] for call in manager.log.call_args_list]
        self.assertFalse(any('complete' in message for message in messages))

    def test_prelaunch_failed_restore_does_not_claim_success(self):
        manager = AutoSyncManager.__new__(AutoSyncManager)
        manager.download_enabled = True
        manager.romm_client = Mock(authenticated=True)
        manager.is_retroarch_running = lambda: False
        manager.log = Mock()
        manager.download_saves_for_specific_game = lambda *a, **kw: manager.log('Download failed')
        manager.sync_before_launch({'rom_id': 1, 'name': 'Game'})
        messages = [call.args[0] for call in manager.log.call_args_list]
        self.assertIn('Download failed', messages)
        self.assertFalse(any('complete' in message for message in messages))

    def test_channel_started_during_download_does_not_settle(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'Game.srm'
            path.write_bytes(b'local')
            manager = AutoSyncManager.__new__(AutoSyncManager)
            manager.is_retroarch_running = Mock(side_effect=[False, True])
            manager.log = Mock()
            sync = Mock()
            sync.api.save_content.return_value = b'remote'
            outcome = save_channels.ChannelOutcome(
                'downloaded', snapshot={'save': {'id': 1}}, backup=True)
            result = manager._write_channel_download(sync, 1, path, outcome)
            self.assertEqual(result.kind, 'failed')
            self.assertEqual(path.read_bytes(), b'local')
            self.assertFalse(path.with_suffix('.srm.part').exists())
            sync.finish_download.assert_not_called()

    def test_active_channel_save_and_states_do_not_fetch(self):
        manager = AutoSyncManager.__new__(AutoSyncManager)
        manager.is_retroarch_running = lambda: True
        manager.log = Mock()
        sync = Mock()
        outcome = save_channels.ChannelOutcome('downloaded', snapshot={'save': {'id': 1}})
        self.assertEqual(manager._write_channel_download(
            sync, 1, Path('Game.srm'), outcome).kind, 'failed')
        self.assertFalse(manager._write_channel_states(sync, {}, None, {}, True))
        self.assertEqual(sync.mock_calls, [])

    def test_manual_restore_backup_failure_and_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'Game.srm'
            dest.write_bytes(b'local')
            backup = dest.with_suffix('.srm.backup')
            backup.write_bytes(b'previous backup')
            retroarch = RetroArchInterface.__new__(RetroArchInterface)
            retroarch.resolve_restore_dest = lambda *a, **k: (Path(tmp), dest.name)
            retroarch.emulator_process_running = lambda: False
            client = Mock()

            def download(*args, **kwargs):
                args[2].write_bytes(b'remote')
                return True

            client.download_save_by_id.side_effect = download
            def failed_backup(source, target):
                target.write_bytes(b'partial backup')
                raise OSError('disk full')

            with patch.object(sync_core.shutil, 'copy2', side_effect=failed_backup):
                result = retroarch.restore_save_version(client, {}, {'id': 1}, 'saves')
            self.assertFalse(result['success'])
            self.assertIn('disk full', result['error'])
            self.assertEqual(dest.read_bytes(), b'local')
            self.assertEqual(backup.read_bytes(), b'previous backup')
            self.assertEqual({p for p in dest.parent.iterdir() if p.suffix != '.lock'}, {dest, backup})
            result = retroarch.restore_save_version(client, {}, {'id': 1}, 'saves')
            self.assertTrue(result['success'])
            self.assertEqual(dest.read_bytes(), b'remote')
            self.assertEqual(next(dest.parent.glob('*.backup-*')).read_bytes(), b'local')

    def test_restore_sharing_violation_preserves_data_and_retries(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / ('遊' * 60 + '.srm')
            dest.write_bytes(b'local')
            retroarch = RetroArchInterface.__new__(RetroArchInterface)
            retroarch.resolve_restore_dest = lambda *a, **k: (dest.parent, dest.name)
            retroarch.emulator_process_running = lambda: False
            client = Mock()
            client.download_save_by_id.side_effect = lambda sid, kind, path, **kw: (
                path.write_bytes(b'remote') > 0)
            replace = os.replace

            def locked(source, target):
                if target == dest:
                    raise PermissionError('sharing violation')
                replace(source, target)

            with patch.object(sync_core.os, 'replace', side_effect=locked):
                result = retroarch.restore_save_version(client, {}, {'id': 1}, 'saves')
            self.assertFalse(result['success'])
            self.assertIn('sharing violation', result['error'])
            self.assertEqual(dest.read_bytes(), b'local')
            self.assertEqual(next(dest.parent.glob('*.backup-*')).read_bytes(), b'local')
            self.assertEqual(list(dest.parent.glob('*.restore-part')), [])
            self.assertTrue(retroarch.restore_save_version(client, {}, {'id': 1}, 'saves')['success'])
            self.assertEqual(dest.read_bytes(), b'remote')

    def test_restore_long_filename_and_copy_collision(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / ('g' * 230 + '.srm')
            retroarch = RetroArchInterface.__new__(RetroArchInterface)
            retroarch.resolve_restore_dest = lambda *a, **k: (dest.parent, dest.name)
            retroarch.emulator_process_running = lambda: False
            client = Mock()
            client.download_save_by_id.side_effect = lambda sid, kind, path, **kw: (
                path.write_bytes(b'remote') > 0)
            self.assertTrue(retroarch.restore_save_version(client, {}, {'id': 1}, 'saves')['success'])
            dest.write_bytes(b'existing slot')
            result = retroarch.restore_save_version(client, {}, {'id': 1}, 'saves', as_copy=True)
            self.assertFalse(result['success'])
            self.assertEqual(dest.read_bytes(), b'existing slot')
            self.assertEqual({p for p in dest.parent.iterdir() if p.suffix != '.lock'}, {dest})

    def test_restore_started_during_backup_preserves_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'Game.srm'
            dest.write_bytes(b'local')
            retroarch = RetroArchInterface.__new__(RetroArchInterface)
            retroarch.resolve_restore_dest = lambda *a, **k: (dest.parent, dest.name)
            retroarch.emulator_process_running = Mock(side_effect=[False, False, False, True])
            client = Mock()
            client.download_save_by_id.side_effect = lambda sid, kind, path, **kw: (
                path.write_bytes(b'remote') > 0)
            result = retroarch.restore_save_version(client, {}, {'id': 1}, 'saves')
            self.assertFalse(result['success'])
            self.assertIn('running', result['error'])
            self.assertEqual(dest.read_bytes(), b'local')
            self.assertEqual(next(dest.parent.glob('*.backup-*')).read_bytes(), b'local')
            self.assertEqual(list(dest.parent.glob('*.restore-part')), [])

    def test_copy_state_case_insensitive_inventory_keeps_slots_above_nine(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            retroarch = RetroArchInterface.__new__(RetroArchInterface)
            retroarch.emulator_process_running = lambda: False
            retroarch.convert_to_retroarch_filename = lambda *a, **kw: 'Game.state'
            retroarch.get_save_files = lambda: {'states': [
                {'name': f'GAME.STATE{n}', 'path': str(root / f'GAME.STATE{n}')}
                for n in range(1, 10)]}
            dest, name = retroarch.resolve_restore_dest({}, {
                'id': 1, 'file_name': 'Game.state'}, 'states',
                as_copy=True, default_dir=root)
            self.assertEqual((dest, name), (root, 'Game.state10'))
            self.assertEqual(list(root.iterdir()), [])

    def test_channel_failed_publish_cleans_staging_and_retries(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'Game.srm'
            path.write_bytes(b'local')
            unrelated = path.with_suffix('.srm.part')
            unrelated.write_bytes(b'another writer')
            manager = AutoSyncManager.__new__(AutoSyncManager)
            manager.is_retroarch_running = lambda: False
            manager.log = Mock()
            sync = Mock()
            sync.api.save_content.return_value = b'remote'
            outcome = save_channels.ChannelOutcome('downloaded', snapshot={'save': {'id': 1}})
            with patch.object(sync_core.os, 'replace', side_effect=PermissionError('locked')):
                result = manager._write_channel_download(sync, 1, path, outcome)
            self.assertEqual(result.kind, 'failed')
            self.assertEqual(path.read_bytes(), b'local')
            self.assertEqual(unrelated.read_bytes(), b'another writer')
            self.assertEqual({p for p in path.parent.iterdir()
                              if p.suffix != '.lock' and '.backup-' not in p.name}, {path, unrelated})
            self.assertEqual([p.read_bytes() for p in path.parent.glob('*.backup-*')], [b'local'])
            sync.finish_download.assert_not_called()
            self.assertEqual(manager._write_channel_download(sync, 1, path, outcome).kind, 'downloaded')
            self.assertEqual(path.read_bytes(), b'remote')

    def test_state_thumbnail_started_during_fetch_is_retryable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'Game.state'
            path.write_bytes(b'local')
            manager = AutoSyncManager.__new__(AutoSyncManager)
            manager.is_retroarch_running = Mock(side_effect=[False, False, True])
            manager.log = Mock()
            sync = Mock()
            sync.api.download.return_value = b'png'
            states = save_channels.LocalStates('core', (
                save_channels.StatePart('0', path, 'same', None),), folder=path.parent, stem='Game')
            snapshot = {'states': {'core': {'0': {
                'content_hash': 'same', 'download_path': '/state',
                'screenshot': {'download_path': '/png'}}}}}
            self.assertFalse(manager._write_channel_states(sync, {}, states, snapshot, False))
            self.assertEqual({p for p in path.parent.iterdir() if p.suffix != '.lock'}, {path})
            self.assertEqual(path.read_bytes(), b'local')
            manager.is_retroarch_running = lambda: False
            self.assertTrue(manager._write_channel_states(sync, {}, states, snapshot, False))
            self.assertEqual(path.with_name(path.name + '.png').read_bytes(), b'png')

    def test_channel_state_failed_publish_preserves_state_and_retries(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'Game.state'
            path.write_bytes(b'local')
            manager = AutoSyncManager.__new__(AutoSyncManager)
            manager.is_retroarch_running = lambda: False
            manager.log = Mock()
            sync = Mock()
            sync.api.download.return_value = b'remote'
            states = save_channels.LocalStates('core', (
                save_channels.StatePart('0', path, 'old', None),), folder=path.parent, stem='Game')
            snapshot = {'states': {'core': {'0': {
                'content_hash': 'new', 'download_path': '/state'}}}}
            with patch.object(sync_core.os, 'replace', side_effect=PermissionError('locked')):
                self.assertFalse(manager._write_channel_states(sync, {}, states, snapshot, True))
            self.assertEqual(path.read_bytes(), b'local')
            self.assertEqual({p for p in path.parent.iterdir()
                              if p.suffix != '.lock' and '.backup-' not in p.name}, {path})
            self.assertEqual([p.read_bytes() for p in path.parent.glob('*.backup-*')], [b'local'])
            self.assertTrue(manager._write_channel_states(sync, {}, states, snapshot, True))
            self.assertEqual(path.read_bytes(), b'remote')

    def test_download_closes_retry_responses_and_stream_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = RomMClient.__new__(RomMClient)
            client.ensure_authenticated = lambda: True
            client.base_url = 'http://localhost'
            client.session = Mock()
            responses = [Mock(status_code=404), Mock(status_code=404),
                         Mock(status_code=200, headers={})]
            responses[-1].iter_content.side_effect = OSError('interrupted')
            client.session.get.side_effect = responses
            self.assertFalse(client.download_save_by_id(
                1, 'saves', Path(tmp) / 'Game.srm', device_id='device', fallback_url='/save'))
            for response in responses:
                response.close.assert_called_once()

    def test_manual_restore_offline_or_started_during_download_keeps_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'Game.state'
            dest.write_bytes(b'local')
            retroarch = RetroArchInterface.__new__(RetroArchInterface)
            retroarch.resolve_restore_dest = lambda *a, **k: (Path(tmp), dest.name)
            client = Mock()
            for success in (False, True):
                with self.subTest(success=success):
                    retroarch.emulator_process_running = Mock(side_effect=[False, True])

                    def download(*args, **kwargs):
                        args[2].write_bytes(b'partial')
                        return success

                    client.download_save_by_id.side_effect = download
                    result = retroarch.restore_save_version(client, {}, {'id': 1}, 'states')
                    self.assertFalse(result['success'])
                    self.assertEqual(dest.read_bytes(), b'local')
                    self.assertEqual(list(dest.parent.glob('*.restore-part')), [])
            client.fetch_screenshot_bytes.assert_not_called()

    def test_manual_restore_active_process_does_not_touch_disk(self):
        retroarch = RetroArchInterface.__new__(RetroArchInterface)
        retroarch.emulator_process_running = lambda: True
        retroarch.resolve_restore_dest = Mock()
        client = Mock()
        result = retroarch.restore_save_version(client, {}, {'id': 1}, 'saves')
        self.assertFalse(result['success'])
        self.assertIn('retry', result['error'])
        retroarch.resolve_restore_dest.assert_not_called()
        client.download_save_by_id.assert_not_called()


if __name__ == '__main__':
    unittest.main()
