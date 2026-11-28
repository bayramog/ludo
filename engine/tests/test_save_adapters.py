"""Portable adapter and restore failure evidence; no emulator or RomM required."""
import io
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import emulator_saves, folder_saves, save_adapters as A
from romm_sync_engine.save_channels import rom_file_for_save
from romm_sync_engine.sync_core import RetroArchInterface, SaveFileHandler


def identity(**changes):
    base = A.SaveIdentity(12, 'Game (USA)/Disc 1.cue', 'retrobat-a',
                          'retroarch', '1.20.0', 'snes9x', '1.63',
                          'state', '10', 'libretro-state', 'windows')
    return replace(base, **changes)


def archive(files):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as z:
        for name, data in files.items():
            z.writestr(name, data)
    stream.seek(0)
    return zipfile.ZipFile(stream)


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'a' / 'Game.state10'
        self.source.parent.mkdir()
        self.source.write_bytes(b'progress')
        self.adapter = A.FileSaveAdapter(identity(), self.source, lambda: False,
                                         exclusive=True, compatible_os={'windows', 'linux'})
        self.pack = self.root / 'state.zip'
        self.adapter.pack(self.pack)

    def test_two_installations_are_explicit_not_autodetected(self):
        target = self.root / 'b' / self.source.name
        other = A.FileSaveAdapter(identity(installation_id='esde-b'), target,
                                  lambda: False, exclusive=True)
        other.restore(self.pack)
        self.assertEqual(target.read_bytes(), b'progress')
        target.write_bytes(b'other progress')
        self.assertEqual(self.source.read_bytes(), b'progress')
        self.assertEqual(other.discover().installation_id, 'esde-b')
        self.assertEqual(A.FileSaveAdapter.read(self.pack).identity.installation_id, 'retrobat-a')

    def test_member_disc_region_core_version_and_slot_are_not_interchangeable(self):
        artifact = A.FileSaveAdapter.read(self.pack)
        for field, value in [('rom_file_id', 13), ('member', 'Game (USA)/Disc 2.cue'),
                             ('member', 'Game (Europe)/Disc 1.cue'), ('slot', '11'),
                             ('runtime', 'standalone'), ('runtime_version', '1.21.0'),
                             ('core', 'bsnes'), ('core_version', '1.64'),
                             ('format', 'unknown'), ('kind', 'save')]:
            with self.subTest(field=field, value=value):
                with self.assertRaisesRegex(ValueError, field):
                    self.adapter.compatibility(replace(artifact,
                                                       identity=replace(artifact.identity,
                                                                        **{field: value})))

    def test_compatible_windows_linux_round_trip_and_unproven_pair_rejected(self):
        target = A.FileSaveAdapter(identity(os='linux', installation_id='linux-a'),
                                  self.root / 'linux.state10', lambda: False,
                                  exclusive=True, compatible_os={'windows', 'linux'})
        target.restore(self.pack)
        linux_pack = self.root / 'linux.zip'
        target.pack(linux_pack)
        self.adapter.restore(linux_pack)
        self.assertEqual(self.source.read_bytes(), b'progress')
        unknown = A.FileSaveAdapter(identity(os='linux'), target.path,
                                   lambda: False, exclusive=True)
        with self.assertRaisesRegex(ValueError, 'no adapter evidence'):
            unknown.restore(self.pack)

    def test_pack_is_stable_and_tampering_is_rejected(self):
        second = self.root / 'second.zip'
        self.adapter.pack(second)
        self.assertEqual(self.pack.read_bytes(), second.read_bytes())
        with zipfile.ZipFile(self.pack) as z:
            manifest = z.read('identity.json')
        with zipfile.ZipFile(second, 'w') as z:
            z.writestr('identity.json', manifest)
            z.writestr('payload', b'corrupt')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            self.adapter.restore(second)
        self.assertEqual(self.source.read_bytes(), b'progress')

    def test_shared_cards_disks_and_containers_have_no_whole_file_fallback(self):
        for format in ('memory-card', 'hdd', 'userdata', 'container'):
            with self.subTest(format=format), self.assertRaisesRegex(ValueError, 'format-aware'):
                A.FileSaveAdapter(identity(format=format), self.source, lambda: False)

    def test_directory_round_trip_keeps_other_game_and_backup(self):
        directory = self.root / 'userdata' / 'game-a'
        directory.mkdir(parents=True)
        (directory / 'slot').write_bytes(b'old')
        other = directory.parent / 'game-b'
        other.mkdir()
        (other / 'slot').write_bytes(b'unrelated')
        adapter = A.DirectorySaveAdapter(identity(kind='save', slot='battery'),
                                         directory, lambda: False, exclusive=True)
        packed = self.root / 'directory.zip'
        adapter.pack(packed)
        (directory / 'slot').write_bytes(b'new')
        adapter.restore(packed)
        self.assertEqual((directory / 'slot').read_bytes(), b'old')
        self.assertEqual((other / 'slot').read_bytes(), b'unrelated')
        backup = next(directory.parent.glob('.game-a.backup-*'))
        self.assertEqual((backup / 'slot').read_bytes(), b'new')

    def test_writer_running_and_starting_during_transfer_are_rejected(self):
        with self.assertRaises(RuntimeError):
            with A.staged_file(self.source, lambda: True):
                self.fail('must not transfer')
        answers = iter([False, True])
        with self.assertRaises(RuntimeError):
            with A.staged_file(self.source, lambda: next(answers)) as staged:
                staged.write_bytes(b'new')
        self.assertEqual(self.source.read_bytes(), b'progress')

    def test_failed_transfer_and_backup_preserve_original(self):
        with self.assertRaises(OSError):
            with A.staged_file(self.source) as staged:
                staged.write_bytes(b'partial')
                raise OSError('transfer failed')
        with patch.object(A.shutil, 'copy2', side_effect=OSError('backup failed')):
            with self.assertRaisesRegex(OSError, 'backup failed'):
                self.adapter.restore(self.pack)
        self.assertEqual(self.source.read_bytes(), b'progress')
        self.assertEqual(list(self.source.parent.glob('*.part')), [])

    def test_repeated_restore_keeps_distinct_backups_and_native_contention(self):
        self.adapter.restore(self.pack)
        self.source.write_bytes(b'second')
        self.adapter.restore(self.pack)
        self.assertEqual({p.read_bytes() for p in self.source.parent.glob('*.backup-*')},
                         {b'progress', b'second'})
        with A.staged_file(self.source):
            with self.assertRaisesRegex(RuntimeError, 'Another restore'):
                self.adapter.restore(self.pack)

    def test_portable_paths_and_case_collisions_rejected_before_any_write(self):
        destination = self.root / 'save'
        destination.mkdir()
        (destination / 'slot').write_bytes(b'old')
        for bad in ('../escape', '/absolute', 'C:/escape', 'save/../escape',
                    'save\\escape', 'save/CON', 'save/name.', 'save/name:stream'):
            with self.subTest(bad=bad), archive({'save/slot': b'new', bad: b'bad'}) as z:
                with self.assertRaises(ValueError):
                    A.restore_roots(z, {'save': destination})
                self.assertEqual((destination / 'slot').read_bytes(), b'old')
        with archive({'save/Slot': b'a', 'save/slot': b'b'}) as z:
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                A.restore_roots(z, {'save': destination})

    def test_failed_second_directory_swap_rolls_back_first_and_keeps_backups(self):
        one, two = self.root / 'one', self.root / 'two'
        for p in (one, two):
            p.mkdir()
            (p / 'slot').write_bytes(p.name.encode())
        real_replace = A.os.replace

        def fail_second(source, destination):
            if Path(destination) == two and Path(source).name.startswith('.two-'):
                raise OSError('failed second commit')
            return real_replace(source, destination)

        with archive({'one/slot': b'new', 'two/slot': b'new'}) as z:
            with patch.object(A.os, 'replace', side_effect=fail_second):
                with self.assertRaisesRegex(OSError, 'second commit'):
                    A.restore_roots(z, {'one': one, 'two': two})
        self.assertEqual((one / 'slot').read_bytes(), b'one')
        self.assertEqual((two / 'slot').read_bytes(), b'two')
        self.assertEqual(len(list(self.root.glob('.*.backup-*'))), 2)

    def test_psp_malformed_pack_cannot_delete_existing_slot(self):
        savedata = self.root / 'PSP' / 'SAVEDATA'
        old = savedata / 'ULUS10064OLD'
        old.mkdir(parents=True)
        (old / 'slot').write_bytes(b'keep')
        packed = self.root / 'bad-psp.zip'
        with zipfile.ZipFile(packed, 'w') as z:
            z.writestr('ULUS10064NEW/slot', b'new')
            z.writestr('ULUS10064NEW/../../escape', b'bad')
        with self.assertRaises(ValueError):
            folder_saves.psp_restore(packed, savedata, 'ULUS10064')
        self.assertEqual((old / 'slot').read_bytes(), b'keep')

    def test_native_windows_process_names_and_scan_errors(self):
        class Process:
            info = {'pid': -1, 'name': 'renamed-core', 'status': 'running',
                    'cmdline': [r'C:\RetroBat\RetroArch.exe']}
        with patch.object(emulator_saves.psutil, 'process_iter', return_value=[Process()]):
            self.assertEqual(emulator_saves.runtime_pids('retroarch'), [-1])
            with patch.object(emulator_saves.os, 'name', 'nt'):
                self.assertEqual(emulator_saves._pids_named('retroarch'), [-1])
        with patch.object(emulator_saves.psutil, 'process_iter',
                          side_effect=emulator_saves.psutil.AccessDenied()):
            with self.assertRaises(emulator_saves.psutil.AccessDenied):
                emulator_saves.runtime_pids('retroarch')

    def test_manual_restore_failed_download_keeps_live_file_and_success_backs_up(self):
        ra = RetroArchInterface.__new__(RetroArchInterface)
        ra.resolve_restore_dest = lambda *a, **k: (self.source.parent, self.source.name)
        entry = {'id': 3}

        class Client:
            success = False

            def download_save_by_id(client, save_id, kind, path, **kwargs):
                Path(path).write_bytes(b'new' if client.success else b'partial')
                return client.success

            def fetch_screenshot_bytes(client, *args):
                return None

        client = Client()
        with patch.object(emulator_saves, 'runtime_pids', return_value=[]):
            self.assertFalse(ra.restore_save_version(client, {}, entry, 'states')['success'])
            self.assertEqual(self.source.read_bytes(), b'progress')
            client.success = True
            self.assertTrue(ra.restore_save_version(client, {}, entry, 'states')['success'])
        self.assertEqual(self.source.read_bytes(), b'new')
        self.assertEqual(next(self.source.parent.glob('*.backup-*')).read_bytes(), b'progress')

    def test_windows_member_matching_and_ambiguous_identical_stems(self):
        files = [{'id': 1, 'file_name': r'Game (USA)\Disc 1.cue'},
                 {'id': 2, 'file_name': r'Game (Europe)\Disc 1.cue'}]
        self.assertIsNone(rom_file_for_save(files, 'Disc 1'))
        self.assertEqual(rom_file_for_save(files[:1], 'Disc 1'), files[0])

    def test_discovery_and_copy_preserve_slots_above_nine(self):
        ra = RetroArchInterface.__new__(RetroArchInterface)
        ra.save_dirs = {'states': self.source.parent}
        ra.get_save_subdir_mode = lambda kind: 'flat'
        ra.emulator_directory_map = {}
        self.assertEqual([p['name'] for p in ra.get_save_files()['states']],
                         [self.source.name])
        handler = SaveFileHandler(lambda *args: None, 'states')
        self.assertTrue(handler.is_save_file(self.source))
        self.assertFalse(handler.is_save_file(str(self.source) + '.backup-123'))
        for slot in range(1, 10):
            self.source.with_name(f'Game.state{slot}').write_bytes(b'keep')
        folder, name = ra.resolve_restore_dest({}, {'file_name': 'Game.state'},
                                              'states', as_copy=True)
        self.assertEqual(folder, self.source.parent)
        self.assertEqual(name, 'Game.state11')
        with self.assertRaises(FileExistsError):
            with A.staged_file(self.source, replace_existing=False) as staged:
                staged.write_bytes(b'must not replace existing slot')
        self.assertEqual(self.source.read_bytes(), b'progress')


if __name__ == '__main__':
    unittest.main()
