"""Windows Wii U save routing, using only temporary consoles and a fake RomM."""
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import cemu_saves, emulator_saves, profiles, sync_core  # noqa: E402


TITLES = {7: '10198f00', 8: '1010ed00'}
FIRST, SECOND = 0x80000001, 0x80000002


def write(path, contents=b''):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(contents)
    return path


class Settings:
    def __init__(self):
        self.data = {}

    def get(self, section, key, default=''):
        return self.data.get((section, key), default)

    def set(self, section, key, value):
        self.data[section, key] = value


class WindowsCemuSync(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = self.root = Path(tmp.name)
        for ctx in (patch.dict(os.environ, HOME=tmp.name, USERPROFILE=tmp.name,
                               APPDATA=str(root / 'Roaming'), LOCALAPPDATA=str(root / 'Local')),
                    patch.object(sync_core, 'IS_WINDOWS', True),
                    patch.object(cemu_saves, 'IS_WINDOWS', True),
                    patch.object(emulator_saves, 'cemu_is_running', return_value=False),
                    patch.object(profiles, 'profiles_in_use', return_value=False),
                    patch.object(sync_core, 'cache_dir', return_value=root / 'cache')):
            ctx.start()
            self.addCleanup(ctx.stop)

        self.exe = write(root / 'Taşınabilir' / 'Cemu.exe')
        self.xml = self.exe.parent / 'portable' / 'settings.xml'
        self.external = root / 'MLC & oyunlar'
        self.configure(self.external)
        self.settings = Settings()
        self.settings.set('Emulators', 'cemu_path', str(self.exe))

        retro = root / 'RetroArch'
        write(retro / 'retroarch.cfg', b'sort_savefiles_by_content_enable = "true"\n')
        self.opt = write(retro / 'config/Cemu/Cemu.opt', b'cemu_account = "80000002"\n')
        self.dll = write(retro / 'cores/cemu_libretro.dll')
        ra = self.ra = sync_core.RetroArchInterface.__new__(sync_core.RetroArchInterface)
        ra.settings = self.settings
        ra.retroarch_executable = str(write(retro / 'retroarch.exe'))
        ra.cores_dir = self.dll.parent
        ra.save_dirs = {'saves': root / 'Saves'}
        self.core = root / 'Saves/wiiu/Cemu/mlc01'
        self.files = {}
        self.console(self.external, 'standalone')
        self.console(self.core, 'core')

        manager = self.manager = sync_core.AutoSyncManager.__new__(sync_core.AutoSyncManager)
        manager.settings, manager.retroarch = self.settings, ra
        manager.log = lambda *a, **k: None
        manager._title_id_index = None
        manager.is_retroarch_running = lambda: False
        games = []
        for rom, low in TITLES.items():
            path = write(root / 'roms/wiiu' / f'{rom}.wua')
            games.append({'rom_id': rom, 'platform_slug': 'wiiu', 'is_downloaded': True,
                          'local_path': str(path), 'file_name': path.name,
                          'romm_data': {'save_target': f'00050000/{low}'}})
        manager.get_games = lambda: games
        manager.romm_client = Mock()
        manager.romm_client.download_save_by_id.side_effect = self.download
        self.op = {'rom_id': 7, 'save_id': 31, 'emulator': 'Cemu', 'file_name': 'autosave.zip'}
        self.server_title = TITLES[7]

    def configure(self, folder, pid=SECOND):
        mlc = str(folder).replace('&', '&amp;')
        write(self.xml, (f'<content><mlc_path>{mlc}</mlc_path>'
                         f'<Account><PersistentId>{pid}</PersistentId></Account>'
                         '</content>').encode('utf-8'))

    def console(self, mlc, label):
        cemu_saves.ensure_default_account(mlc)
        cemu_saves.add_account(mlc, 'Player 2', SECOND)
        for rom, low in TITLES.items():
            for pid in (FIRST, SECOND):
                path = mlc / 'usr/save/00050000' / low / 'user' / f'{pid:08x}' / 'save.dat'
                data = f'{label}-{rom}-{pid}'.encode()
                self.files[write(path, data)] = data

    def download(self, save_id, kind, target, **kwargs):
        self.assertEqual((save_id, kind, kwargs['device_id']), (31, 'saves', None))
        with zipfile.ZipFile(target, 'w') as archive:
            archive.writestr(f'{self.server_title}/user/80000001/save.dat', b'restored')
        return True

    def check_sync(self, expected):
        manager = self.manager
        inst, pid = manager._cemu_target(rom_id=7)
        self.assertEqual((inst.mlc, pid), (expected, SECOND))
        rows = manager._cemu_inventory_entries()
        self.assertCountEqual([r['rom_id'] for r in rows], TITLES)
        for row in rows:
            low = TITLES[row['rom_id']]
            source = expected / 'usr/save/00050000' / low / 'user/80000002/save.dat'
            # A portable RomM pack always normalizes the selected account to 80000001.
            with zipfile.ZipFile(row['_path']) as archive:
                member = f'{low}/user/80000001/save.dat'
                self.assertEqual([i.filename for i in archive.infolist() if not i.is_dir()], [member])
                self.assertEqual(archive.read(member), self.files[source])

        self.assertTrue(manager._restore_standalone_save(self.op, 'device', None))
        manager.romm_client.confirm_save_downloaded.assert_called_once()
        self.files[expected / 'usr/save/00050000/10198f00/user/80000002/save.dat'] = b'restored'
        self.assert_files()

        self.server_title = TITLES[8]
        self.assertFalse(manager._restore_standalone_save(self.op, 'device', None))
        manager.romm_client.confirm_save_downloaded.assert_called_once()
        self.assert_files()

    def assert_files(self):
        self.assertEqual({p: p.read_bytes() for p in self.root.rglob('save.dat')
                          if self.root / 'cache' not in p.parents}, self.files)

    def test_portable_xml_and_active_account(self):
        self.assertFalse(self.ra.wiiu_on_core())
        self.check_sync(self.external)

    def test_explicit_mlc_wins_over_xml(self):
        custom = self.root / 'Özel MLC'
        self.console(custom, 'override')
        self.settings.set('Emulators', 'cemu_mlc_dir', str(custom))
        self.check_sync(custom)

    def test_core_uses_its_own_console_and_option(self):
        self.configure(self.external, FIRST)
        self.settings.set('CoreOverrides', 'wiiu', 'cemu')
        self.assertEqual(self.ra.get_available_cores()['cemu'], str(self.dll))
        self.assertTrue(self.ra.wiiu_on_core())
        self.check_sync(self.core)

    def assert_deferred(self):
        self.assertEqual(self.manager._cemu_inventory_entries(), [])
        self.assertFalse(self.manager._restore_standalone_save(self.op, 'device', None))
        self.manager.romm_client.download_save_by_id.assert_not_called()
        self.manager.romm_client.confirm_save_downloaded.assert_not_called()
        self.assert_files()

    def test_detached_drive_does_not_redirect_restores(self):
        missing = self.root / 'Offline'
        self.configure(missing)
        self.assert_deferred()
        self.assertFalse(missing.exists())
        self.configure(self.external)
        self.settings.set('Emulators', 'cemu_mlc_dir', str(missing))
        self.assert_deferred()
        self.assertFalse(missing.exists())

    def test_unknown_accounts_do_not_overwrite_the_first_player(self):
        self.configure(self.external, 0x80000009)
        self.assert_deferred()
        self.settings.set('CoreOverrides', 'wiiu', 'cemu')
        write(self.opt, b'cemu_account = "80000009"\n')
        self.assert_deferred()

    def test_missing_pinned_build_does_not_switch_consoles(self):
        self.exe.unlink()
        self.assertFalse(self.ra.wiiu_on_core())
        self.assert_deferred()
        # An explicit choice of the installed core is still valid.
        self.settings.set('CoreOverrides', 'wiiu', 'cemu')
        self.assertTrue(self.ra.wiiu_on_core())
        self.check_sync(self.core)

    def test_per_game_and_folder_options_win_over_the_core(self):
        self.settings.set('CoreOverrides', 'wiiu', 'cemu')
        write(self.opt.with_name('wiiu.opt'), b'cemu_account = "80000001"\n')
        write(self.opt.with_name('7.opt'), b'cemu_account = "80000002"\n')
        self.assertEqual(self.manager._cemu_target(rom_id=7)[1], SECOND)
        self.assertEqual(self.manager._cemu_target(rom_id=8)[1], FIRST)
        rows = self.manager._cemu_inventory_entries()
        self.assertCountEqual([r['rom_id'] for r in rows], TITLES)
        for row in rows:
            rom = row['rom_id']
            pid = SECOND if rom == 7 else FIRST
            with zipfile.ZipFile(row['_path']) as archive:
                self.assertEqual(archive.read(f'{TITLES[rom]}/user/80000001/save.dat'),
                                 f'core-{rom}-{pid}'.encode())
        self.op['rom_id'] = 8
        self.server_title = TITLES[8]
        self.assertTrue(self.manager._restore_standalone_save(self.op, 'device', None))
        self.files[self.core / 'usr/save/00050000/1010ed00/user/80000001/save.dat'] = b'restored'
        self.assert_files()

    def test_folder_game_uses_the_rpx_parent_for_content_sorting(self):
        self.settings.set('CoreOverrides', 'wiiu', 'cemu')
        game = self.root / 'roms/wiiu/Unpacked'
        write(game / 'code/game.rpx')
        self.manager.get_games()[0]['local_path'] = str(game)
        drive = self.root / 'Saves/code/Cemu/mlc01'
        self.console(drive, 'unpacked')
        inst, pid = self.manager._cemu_target(rom_id=7)
        self.assertEqual((inst.mlc, pid), (drive, SECOND))
        self.assertTrue(self.manager._restore_standalone_save(self.op, 'device', None))
        self.files[drive / 'usr/save/00050000/10198f00/user/80000002/save.dat'] = b'restored'
        self.assert_files()

    def test_replacing_mlc_at_same_path_during_download_is_not_confirmed(self):
        # The same drive letter, configured path and account can belong
        # to a different portable console by the time the download ends.
        parked = self.root / 'disconnected'

        def replace_drive(*args, **kw):
            result = self.download(*args, **kw)
            self.external.rename(parked)
            self.files = {(parked / p.relative_to(self.external)
                           if p.is_relative_to(self.external) else p): data
                          for p, data in self.files.items()}
            self.console(self.external, 'replacement')
            return result

        client = self.manager.romm_client
        client.download_save_by_id.side_effect = replace_drive
        self.assertFalse(self.manager._restore_standalone_save(self.op, 'device', None))
        client.confirm_save_downloaded.assert_not_called()
        self.assert_files()

    def download_parts(self, save_id, kind, target, **kwargs):
        self.download(save_id, kind, target, **kwargs)
        with zipfile.ZipFile(target, 'a') as archive:
            archive.writestr('10198f00/user/common/shared.dat', b'new')
        return True

    def test_restore_before_first_boot_creates_default_mlc(self):
        write(self.xml, b'<content/>')
        mlc = self.xml.parent / 'mlc01'
        self.assertFalse(mlc.exists())
        self.assertTrue(self.manager._restore_standalone_save(self.op, 'device', None))
        self.files[mlc / 'usr/save/00050000/10198f00/user/80000001/save.dat'] = b'restored'
        self.assert_files()
        self.manager.romm_client.confirm_save_downloaded.assert_called_once()

    def test_failed_backup_leaves_no_partial_snapshot(self):
        copy = shutil.copytree
        target = self.external / 'usr/save/00050000/10198f00/user'
        common = write(target / 'common/shared.dat', b'old')
        client = self.manager.romm_client
        client.download_save_by_id.side_effect = self.download_parts

        def full_disk(src, dest, *args, **kwargs):
            copy(src, dest, *args, **kwargs)
            raise OSError('backup disk full')

        with patch.object(shutil, 'copytree', full_disk):
            self.assertFalse(self.manager._restore_standalone_save(self.op, 'device', None))
        client.confirm_save_downloaded.assert_not_called()
        self.assert_files()
        self.assertEqual(common.read_bytes(), b'old')
        backups = cemu_saves.backup_dir_for(self.root / 'cache')
        self.assertFalse(any(p.is_file() for p in backups.rglob('*')))

    def test_cemu_starting_during_backup_defers_the_restore(self):
        copy = shutil.copytree

        def start_cemu(*args, **kwargs):
            result = copy(*args, **kwargs)
            emulator_saves.cemu_is_running.return_value = True
            return result

        with patch.object(shutil, 'copytree', start_cemu):
            self.assertFalse(self.manager._restore_standalone_save(self.op, 'device', None))
        self.assertTrue(emulator_saves.cemu_is_running.return_value)
        self.manager.romm_client.confirm_save_downloaded.assert_not_called()
        self.assert_files()

    def test_locked_common_folder_rolls_back_account_and_common(self):
        target = self.external / 'usr/save/00050000/10198f00/user'
        common = write(target / 'common/shared.dat', b'old')
        client = self.manager.romm_client
        client.download_save_by_id.side_effect = self.download_parts
        rename = Path.rename
        blocked = []

        def lock_common(src, dest):
            if src.name == 'common' and dest == common.parent:
                blocked.append(dest)
                raise PermissionError('sharing violation')
            return rename(src, dest)

        with patch.object(Path, 'rename', lock_common):
            self.assertFalse(self.manager._restore_standalone_save(self.op, 'device', None))
        self.assertEqual(blocked, [common.parent])
        client.confirm_save_downloaded.assert_not_called()
        self.assert_files()
        self.assertEqual(common.read_bytes(), b'old')
        self.assertFalse(list(target.parent.glob('.ludo-*')))

    def test_failed_rollback_keeps_original_and_recovers_other_parts(self):
        target = self.external / 'usr/save/00050000/10198f00/user'
        common = write(target / 'common/shared.dat', b'old')
        client = self.manager.romm_client
        client.download_save_by_id.side_effect = self.download_parts
        rename = Path.rename

        def locked(src, dest):
            if dest == common.parent:
                raise PermissionError('sharing violation')
            return rename(src, dest)

        self.manager.log = Mock()
        with patch.object(Path, 'rename', locked):
            self.assertFalse(self.manager._restore_standalone_save(self.op, 'device', None))
        client.confirm_save_downloaded.assert_not_called()
        work, = target.parent.glob('.ludo-*')
        self.files[work / 'account/save.dat'] = b'restored'
        self.assert_files()
        self.assertEqual((work / 'old-common/shared.dat').read_bytes(), b'old')
        self.assertIn(str(work), self.manager.log.call_args.args[0])

    def test_partial_archive_read_keeps_both_old_parts_and_can_retry(self):
        target = self.external / 'usr/save/00050000/10198f00/user'
        common = write(target / 'common/shared.dat', b'old')
        client = self.manager.romm_client
        client.download_save_by_id.side_effect = self.download_parts
        original = zipfile.ZipFile.read

        def interrupted(archive, item, *args, **kw):
            if getattr(item, 'filename', item).endswith('shared.dat'):
                raise OSError('external drive full')
            return original(archive, item, *args, **kw)

        with patch.object(zipfile.ZipFile, 'read', interrupted):
            self.assertFalse(self.manager._restore_standalone_save(self.op, 'device', None))
        client.confirm_save_downloaded.assert_not_called()
        self.assert_files()
        self.assertEqual(common.read_bytes(), b'old')
        self.assertTrue(self.manager._restore_standalone_save(self.op, 'device', None))
        self.files[target / '80000002/save.dat'] = b'restored'
        self.assert_files()
        self.assertEqual(common.read_bytes(), b'new')
        client.confirm_save_downloaded.assert_called_once()
        backups = cemu_saves.backup_dir_for(self.root / 'cache')
        self.assertEqual([p.read_bytes() for p in backups.rglob('shared.dat')], [b'old'])

    def test_change_during_download_is_not_confirmed(self):
        def change_account(*args, **kw):
            result = self.download(*args, **kw)
            self.configure(self.external, FIRST)
            return result

        client = self.manager.romm_client
        client.download_save_by_id.side_effect = change_account
        self.assertFalse(self.manager._restore_standalone_save(self.op, 'device', None))
        client.download_save_by_id.assert_called_once()
        client.confirm_save_downloaded.assert_not_called()
        self.assert_files()

    def test_invalid_account_file_never_becomes_a_new_default(self):
        file = self.external / 'usr/save/system/act/80000002/account.dat'
        file.write_bytes(b'incomplete')
        self.assert_deferred()
        self.assertEqual(file.read_bytes(), b'incomplete')

    def test_running_emulator_blocks_download(self):
        with patch.object(emulator_saves, 'cemu_is_running', return_value=True):
            self.assert_deferred()
        self.settings.set('CoreOverrides', 'wiiu', 'cemu')
        self.manager.is_retroarch_running = lambda: True
        self.assert_deferred()


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    unittest.main()
