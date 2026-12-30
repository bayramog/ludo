"""Windows RPCS3. Temporary games, profiles and drives. Never start an emulator."""
import io
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import (ps3_install, ps3_packages, rpcs3_common, sigil_saves,  # noqa: E402
                              sync_core, windows_emulators as win, windows_rpcs3 as rpc)

GAME, OTHER, USER = 'BLUS31426', 'BLES00020', '00000002'
real_pids = win.pids


def write(path, data=b''):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode())
    return path


def sfo(title):
    raw = title.encode() + b'\0'
    return (struct.pack('<4sIIII', b'\0PSF', 0x101, 36, 48, 1)
            + struct.pack('<HHIII', 0, 0x0204, len(raw), len(raw), 0)
            + b'TITLE_ID'.ljust(12, b'\0') + raw)


def unit(*names):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as z:
        for name in names:
            z.writestr(name, b'cloud')
    return data.getvalue()


class Settings(dict):
    def get(self, section, key, default=''):
        return super().get((section, key), default)


class WindowsRPCS3(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name).resolve()
        self.exe = write(root / 'PS3 İstanbul 東京' / 'custom.exe', b'MZ Cannot install invalid package')
        self.data = self.exe.parent
        self.drive = root / 'PS3 Saves'
        self.vfs = write(self.data / 'config/vfs.yml',
                         f"\ufeff/dev_hdd0/: '{self.drive.as_posix()}' # moved\r\n")
        self.flash = write(self.data / 'dev_flash/vsh/etc/version.txt', 'installed')
        self.ini = write(self.data / 'GuiConfigs/persistent_settings.dat', '[Users]\nactive_user=' + USER)
        self.home = self.drive / 'home'
        self.savedata = self.home / USER / 'savedata'
        self.local = write(self.savedata / (GAME + '-A') / 'DATA', b'here')
        self.other = write(self.savedata / (OTHER + '-B') / 'DATA', b'other')
        self.one = write(self.home / '00000001/savedata' / (GAME + '-A') / 'DATA', b'one')
        self.rom = root / 'roms/Disc'
        write(self.rom / 'PS3_GAME/PARAM.SFO', sfo(GAME))
        write(self.rom / 'PS3_GAME/USRDIR/EBOOT.BIN')
        self.settings = Settings()
        self.settings['Emulators', 'rpcs3_path'] = str(self.exe)
        self.settings['CoreOverrides', 'ps3'] = 'standalone:rpcs3'
        self.ra = ra = sync_core.RetroArchInterface.__new__(sync_core.RetroArchInterface)
        ra.settings = self.settings
        ra.retroarch_executable = str(root / 'retroarch.exe')
        ra.bios_manager = Mock(system_dir=str(root / 'bios'))
        ra.get_available_cores = lambda: {'rpcs3': 'rpcs3'}
        self.m = m = sync_core.AutoSyncManager.__new__(sync_core.AutoSyncManager)
        m.retroarch = ra
        m.is_retroarch_running = lambda: False
        m.log = Mock()
        m.get_games = lambda: [{'rom_id': 7, 'is_downloaded': True, 'platform_slug': 'ps3',
                                'local_path': str(self.rom)}]
        for ctx in (patch.dict(os.environ, RPCS3_CONFIG_DIR=''),
                    patch.object(rpc.profiles, 'profiles_in_use', return_value=False),
                    patch.object(rpcs3_common, 'IS_WINDOWS', True),
                    patch.object(sync_core, 'IS_WINDOWS', True),
                    patch.object(sync_core, 'cache_dir', return_value=root / 'cache'),
                    patch.object(sync_core, 'machine_cache_dir', return_value=root / 'machine'),
                    patch.object(win, 'pids', return_value=[])):
            ctx.start()
            self.addCleanup(ctx.stop)

    def play(self, rom=None):
        return self.ra.build_launch_command(str(rom or self.rom), 'PlayStation 3', platform_slug='ps3')

    def restore(self, *names):
        data = unit(*(names or [GAME + '-A/DATA']))
        return self.m._restore_folder_save({'rom_id': 7, '_data': data}, None, None)

    def test_selected_exe_profile_real_drive_and_disc(self):
        original = self.vfs.read_bytes()
        cmd, error = self.play()
        self.assertIsNone(error)
        self.assertEqual(cmd, [str(self.exe), '--no-gui', '--fullscreen', '--user-id', USER, str(self.rom)])
        self.assertEqual(self.ra.ps3_installer(), (str(self.exe), self.drive, ''))
        self.assertEqual(rpc.target(self.ra).flash, self.data / 'dev_flash')
        self.assertEqual(self.vfs.read_bytes(), original)
        self.assertIsNone(self.ra.ps3_link().core)
        self.assertFalse((self.data / 'config/dev_hdd0').exists())

    def test_defaults_portable_and_config_environment(self):
        root = self.root / 'another build'
        root.mkdir()
        os.environ['RPCS3_CONFIG_DIR'] = str(root) + os.sep
        self.assertEqual(rpc.installation(self.exe).drive, root / 'dev_hdd0')
        os.environ['RPCS3_CONFIG_DIR'] = str(root / 'dummy.exe')
        self.assertEqual(rpc.installation(self.exe).root, root)
        portable = self.data / 'portable'
        write(portable / 'config/vfs.yml', f'"$(EmulatorDir)": "{root.as_posix()}"\n'
              '/dev_hdd0/: ""\n/dev_flash/: $(EmulatorDir)Firmware\n')
        selected = rpc.installation(self.exe)
        self.assertEqual(selected.root, portable)
        self.assertEqual(selected.flash, root / 'Firmware')
        self.assertEqual(selected.drive, root / 'dev_hdd0')
        self.assertFalse(selected.drive.exists())
        self.settings['Emulators', 'rpcs3_data_dir'] = str(self.data)
        self.assertIsNone(self.play()[0])

    def test_offline_or_old_pin_never_falls_through(self):
        with patch.object(win, 'candidates', return_value=[str(self.exe)]) as candidates:
            self.settings['Emulators', 'rpcs3_path'] = str(self.root / 'detached/missing.exe')
            self.assertIsNone(self.play()[0])
            self.assertIsNone(self.ra.ps3_installer()[0])
            self.assertFalse(self.restore())
            candidates.assert_not_called()
        self.settings['Emulators', 'rpcs3_path'] = str(write(self.root / 'old.exe', b'MZ'))
        self.assertIsNone(self.play()[0])

    def test_retrobat_needs_real_vfs_agreement(self):
        bat = self.root / 'RetroBat'
        write(bat / 'retrobat.exe')
        exe = write(bat / 'emulators/rpcs3/rpcs3.exe', self.exe.read_bytes())
        expected = bat / 'saves/ps3/rpcs3/dev_hdd0'
        expected.mkdir(parents=True)
        with self.assertRaises(ValueError):
            rpc.installation(exe)
        write(exe.parent / 'config/vfs.yml', f'/dev_hdd0/: {expected.as_posix()}')
        self.assertEqual(rpc.installation(exe).drive, expected)

    def test_bad_vfs_stops_before_download(self):
        for raw in ('relative/path', '"broken', str(self.root / 'missing/disk'),
                    'foo\n/dev_hdd0/: bar', '$(Unknown)path'):
            write(self.vfs, '/dev_hdd0/: ' + raw)
            self.assertIsNone(self.play()[0])
            self.assertFalse(self.restore())
        self.assertFalse((self.root / 'cache/incoming_saves').exists())

    def test_ambiguous_or_foreign_profile(self):
        self.ini.unlink()
        self.assertFalse(self.restore())
        self.settings['Emulators', 'rpcs3_user'] = USER
        self.assertEqual(self.play()[0][-2], USER)
        for value in ('00000000', '../00000001', '00000042'):
            self.settings['Emulators', 'rpcs3_user'] = value
            self.assertIsNone(self.play()[0])
        self.assertEqual(self.one.read_bytes(), b'one')

    def test_firmware_native_argv_and_result(self):
        self.flash.unlink()
        pup = write(self.root / 'bios/rpcs3/ps3updat.pup')
        run = Mock()

        def call(folder, args):
            return [str(self.exe), *args]

        self.assertTrue(rpcs3_common.install_firmware(self.data / 'dev_flash', pup.parent, call, run))
        self.assertEqual(run.call_args.args[0], [str(self.exe), '--headless', '--installfw', str(pup)])
        run.side_effect = lambda *a, **kw: write(self.flash)
        self.assertIsNone(rpcs3_common.install_firmware(self.data / 'dev_flash', pup.parent, call, run))

    def test_installed_game_and_wrong_title(self):
        game = self.drive / 'game' / GAME
        write(game / 'USRDIR/EBOOT.BIN')
        write(game / 'PARAM.SFO', sfo(GAME))
        self.assertEqual(self.play(game)[0][-1], str(game))
        write(game / 'PARAM.SFO', sfo(OTHER))
        self.assertIsNone(self.play(game)[0])
        self.assertIsNone(self.play(write(self.root / 'raw.pkg'))[0])

    def test_romm_never_confirms_a_deferred_ps3_restore(self):
        client = self.m.romm_client = Mock()

        def fetch(save_id, kind, dest, **kwargs):
            self.assertIsNone(kwargs['device_id'])
            dest.write_bytes(unit(GAME + '-A/DATA'))
            write(self.local, b'played again')
            return True

        client.download_save_by_id.side_effect = fetch
        op = {'rom_id': 7, 'save_id': 51, 'file_name': 'autosave.zip'}
        self.assertFalse(self.m._restore_folder_save(op, 'device', 'session'))
        client.download_save_by_id.assert_called_once()
        client.confirm_save_downloaded.assert_not_called()
        self.assertEqual(self.local.read_bytes(), b'played again')

    def test_late_start_changed_user_disk_and_progress_defer(self):
        def during(action):
            def fetch(op, staged, *args):
                staged.write_bytes(op['_data'])
                action()
                return True
            with patch.object(self.m, '_stage_save', fetch):
                self.assertFalse(self.restore())
        with patch.object(win, 'pids', return_value=[77]):
            with patch.object(self.m, '_stage_save') as stage:
                self.assertFalse(self.restore())
                stage.assert_not_called()
        with patch.object(win, 'pids', return_value=[]) as pids:
            during(lambda: setattr(pids, 'return_value', [42]))
        during(lambda: write(self.ini, '[Users]\nactive_user=00000001'))
        write(self.ini, '[Users]\nactive_user=' + USER)
        during(lambda: write(self.local, b'played again'))
        during(lambda: write(self.vfs, '/dev_hdd0/: $(EmulatorDir)other'))
        self.assertEqual(self.local.read_bytes(), b'played again')
        self.assertEqual(self.one.read_bytes(), b'one')

    def test_wrong_and_mixed_game_archives_never_write(self):
        for names in [(OTHER + '-B/DATA',), (GAME + '-A/DATA', OTHER + '-B/DATA'),
                      (GAME + '-A/../bad',), (GAME + '-A/DATA:stream',)]:
            self.assertFalse(self.restore(*names))
        self.assertEqual(self.local.read_bytes(), b'here')
        self.assertEqual(self.other.read_bytes(), b'other')

    def test_core_and_standalone_stay_separate(self):
        self.settings['CoreOverrides', 'ps3'] = 'rpcs3'
        system = Path(self.ra.bios_manager.system_dir)
        core = system / 'rpcs3/dev_hdd0'
        core.mkdir(parents=True)
        self.assertEqual(rpc.target(self.ra).drive, core)
        self.assertEqual(self.ra.ps3_installer()[1], core)
        self.settings['CoreOverrides', 'ps3'] = ''
        self.assertEqual(rpc.target(self.ra).drive, self.drive)

    def test_different_install_with_same_title_is_not_the_selected_game(self):
        self.rom = self.root / 'other/game' / GAME
        write(self.rom / 'USRDIR/EBOOT.BIN')
        write(self.rom / 'PARAM.SFO', sfo(GAME))
        self.assertIsNone(self.play()[0])
        self.assertFalse(self.restore())

    def test_iso_and_missing_firmware(self):
        iso = write(self.root / 'Disc.iso')
        self.assertEqual(self.play(iso)[0][-1], str(iso))
        self.flash.unlink()
        self.assertIn('PS3UPDAT.PUP', self.play(iso)[1])

    def test_package_identity_must_match_installed_sfo(self):
        raw = bytearray(0x90)
        raw[:4] = b'\x7fPKG'
        struct.pack_into('>HHII', raw, 4, 0, 1, 0x80, 1)
        struct.pack_into('>Q', raw, 0x18, len(raw))
        struct.pack_into('>III', raw, 0x80, 2, 4, 5)
        raw[0x30:0x40] = ('UP0001-' + GAME).encode()
        self.rom = write(self.root / 'Game.pkg', bytes(raw))
        installed = self.drive / 'game' / GAME
        write(installed / 'USRDIR/EBOOT.BIN')
        write(installed / 'PARAM.SFO', sfo(GAME))
        self.assertEqual(rpc.snapshot(self.m, 7).disc, installed)
        write(installed / 'PARAM.SFO', sfo(OTHER))
        with patch.object(self.m, '_stage_save') as stage:
            self.assertFalse(self.restore())
            stage.assert_not_called()

    def test_profile_needs_explicit_user_when_ludo_is_shared(self):
        with patch.object(rpc.profiles, 'profiles_in_use', return_value=True):
            self.assertIsNone(self.play()[0])
            self.assertFalse(self.restore())
            self.settings['Emulators', 'rpcs3_user'] = '00000001'
            self.assertEqual(self.play()[0][-2], '00000001')
            self.assertEqual(rpc.snapshot(self.m, 7).data, self.one.parent.parent)

    def test_failure_before_promotion_keeps_local_save(self):
        def restore(data, game, layout, disc, root, **kw):
            write(rpc._mirror(Path(root), USER) / (GAME + '-A/DATA'), b'cloud')
            write(self.local, b'new progress')
        with patch.object(rpc, 'collect', return_value=(unit(GAME + '-A/DATA'), 1)), \
                patch.object(sigil_saves, 'restore', restore):
            self.assertFalse(self.restore())
        self.assertEqual(self.local.read_bytes(), b'new progress')
        self.assertEqual(self.one.read_bytes(), b'one')

    def test_renamed_process(self):
        proc = Mock(info={'pid': 42, 'exe': str(self.exe), 'name': 'custom.exe'})
        with patch('psutil.process_iter', return_value=[proc]):
            self.assertEqual(real_pids('rpcs3', self.settings), [42])

    def test_linked_save_is_not_followed(self):
        try:
            os.link(self.one, self.local.parent / 'extra')
        except OSError:
            self.skipTest('hard links unavailable')
        self.assertFalse(self.restore())
        self.assertEqual(self.one.read_bytes(), b'one')

    def roundtrip(self):
        units = self.m._ps3_units()
        self.assertEqual([u[:3] for u in units], [('ps3', 7, GAME.lower())])
        with zipfile.ZipFile(units[0][3](self.root / 'save.zip')) as z:
            self.assertEqual(z.read(GAME + '-A/DATA'), b'here')
        self.assertTrue(self.restore(), self.m.log.call_args)
        self.assertEqual(self.local.read_bytes(), b'cloud')
        self.assertEqual(self.one.read_bytes(), b'one')
        self.assertEqual(self.other.read_bytes(), b'other')
        self.assertFalse((self.drive / 'dev_hdd0').exists())
        backup, = (self.root / 'cache/save_backups/ps3' / USER).glob('*.zip')
        with zipfile.ZipFile(backup) as z:
            self.assertEqual(z.read(GAME + '-A/DATA'), b'here')

    def test_sigil_roundtrip(self):
        if not sigil_saves.available():
            if os.name == 'nt':
                self.fail('The packaged Windows runtime needs sigil.dll')
            self.skipTest('native Sigil is not bundled on this host')
        self.roundtrip()

    def test_staging_and_backup_without_native_library(self):
        def collect(game, layout, disc, root, **kw):
            self.assertEqual(kw['profile'], USER)
            saved = rpc._mirror(Path(root), USER)
            stream = io.BytesIO()
            with zipfile.ZipFile(stream, 'w') as z:
                for path in saved.glob('*/DATA'):
                    z.writestr(path.relative_to(saved).as_posix(), path.read_bytes())
            return Mock(data=stream.getvalue())

        def restore(data, game, layout, disc, root, **kw):
            self.assertEqual(kw['profile'], USER)
            write(rpc._mirror(Path(root), USER) / (GAME + '-A/DATA'), b'cloud')

        with patch.object(sigil_saves, 'available', return_value=True), \
                patch.object(sigil_saves, 'collect', collect), patch.object(sigil_saves, 'restore', restore):
            self.roundtrip()

    def package(self, title=GAME, after=lambda: None):
        pkg = ps3_packages.Package(write(self.root / 'Game.pkg', b'package'), '',
                                   'UP0001-' + GAME + '_00-A', GAME, 'game', '', '', 7, False)
        write(self.data / 'library.dll', b'dll')

        def run(cmd, **options):
            work = Path(cmd[0]).parent
            self.assertNotEqual(work, self.data)
            self.assertEqual(Path(cmd[0]).read_bytes(), self.exe.read_bytes())
            self.assertEqual((work / 'library.dll').read_bytes(), b'dll')
            self.assertNotIn('RPCS3_CONFIG_DIR', options['env'])
            self.assertFalse((work / 'config/vfs.yml').exists())
            self.assertEqual(cmd[1:3], ['--headless', '--installpkg'])
            new = work / 'dev_hdd0/game' / GAME
            write(new / 'PARAM.SFO', sfo(title))
            write(new / 'USRDIR/EBOOT.BIN', b'installed')
            write(work / 'log/RPCS3.log', 'Successfully installed C:\\in\\000.pkg (title_id=' + title + ')')
            write(work / 'dev_hdd0/home/00000001/exdata' / (pkg.content_id + '.rap'), b'fixture')
            after()

        ps3_install.install(self.exe, self.drive, GAME, [pkg], self.root / 'records',
                            run=run, env={'RPCS3_CONFIG_DIR': str(self.data)},
                            selected=lambda: rpc.target(self.ra), running=self.ra.ps3_running)

    def test_headless_package_install_is_private(self):
        self.package()
        game = self.drive / 'game' / GAME
        self.assertEqual((game / 'USRDIR/EBOOT.BIN').read_bytes(), b'installed')
        self.assertTrue(list((self.home / USER / 'exdata').glob('*.rap')))
        self.assertFalse((self.home / '00000001/exdata').exists())
        self.assertEqual(self.local.read_bytes(), b'here')

    def test_extra_licence_follows_the_selected_user_on_install_and_remove(self):
        pkg = ps3_packages.Package(write(self.root / 'Unlock.pkg', b'package'), '',
                                   'UP0001-' + GAME + '_00-KEY', GAME, 'licence', '', '', 7,
                                   False, folder=ps3_packages.EXDATA)
        name = 'UP0001-' + GAME + '_00-DLC.rap'
        other = write(self.home / '00000001/exdata' / name, b'other')
        mine = self.home / USER / 'exdata' / name

        def run(cmd, **options):
            work = Path(cmd[0]).parent
            write(work / 'log/RPCS3.log', 'Successfully installed C:/in/000.pkg')
            write(work / 'dev_hdd0/home/00000001/exdata' / name, b'mine')

        def install(packages):
            ps3_install.install(self.exe, self.drive, GAME, packages, self.root / 'records',
                                only_extras=True, run=run, selected=lambda: rpc.target(self.ra),
                                running=self.ra.ps3_running)

        install([pkg])
        self.assertEqual(mine.read_bytes(), b'mine')
        self.assertEqual(other.read_bytes(), b'other')
        write(self.ini, '[Users]\nactive_user=00000001')
        with self.assertRaises(ps3_packages.PackageError):
            install([])
        write(self.ini, '[Users]\nactive_user=' + USER)
        install([])
        self.assertFalse(mine.exists())
        self.assertEqual(other.read_bytes(), b'other')

    def test_package_title_and_late_user_change(self):
        with self.assertRaises(ps3_packages.PackageError):
            self.package(OTHER)
        with self.assertRaises(ps3_packages.PackageError):
            self.package(after=lambda: write(self.ini, '[Users]\nactive_user=00000001'))
        self.assertFalse((self.drive / 'game' / GAME).exists())


if __name__ == '__main__':
    unittest.main()
