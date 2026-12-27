"""Windows Wii U launch and install selection, with no emulator processes."""
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import (  # noqa: E402
    cemu_saves, profiles, switch_emulators, sync_core, windows_cemu, windows_emulators)


def write(path, text=''):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    return path


class WindowsCemu(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.exe = write(self.home / 'Arşiv/USB/Cemu-2/Cemu.exe')
        self.portable = self.exe.parent / 'portable'
        self.xml = self.portable / 'settings.xml'
        self.game = write(self.home / 'Oyunlar/Test.wua')
        self.options = {('Emulators', 'cemu_path'): str(self.exe)}
        self.settings = SimpleNamespace(
            get=lambda section, key, default='': self.options.get((section, key), default),
            set=lambda section, key, value: self.options.update({(section, key): value}))
        self.ra = sync_core.RetroArchInterface.__new__(sync_core.RetroArchInterface)
        self.ra.settings = self.settings
        self.ra.retroarch_executable = None
        self.ra.bios_manager = None
        self.ra._gamescope_running = lambda: False
        self.ra._menu_toggle_combo = lambda: ''
        self.ra._info_dir_override = lambda *a: ''
        self.ra._profile_save_dirs = lambda: None
        for ctx in (
                patch.dict(os.environ, APPDATA=str(self.home / 'Roaming'), HOME=tmp.name,
                           LOCALAPPDATA=str(self.home / 'Local'), USERPROFILE=tmp.name),
                patch.object(cemu_saves, 'IS_WINDOWS', True),
                patch.object(sync_core, 'IS_WINDOWS', True),
                patch.object(switch_emulators, '_shared_settings', return_value=self.settings),
                patch.object(profiles, 'profiles_in_use', return_value=False)):
            ctx.start()
            self.addCleanup(ctx.stop)

    def launch(self, path=None, core=None):
        return self.ra.build_launch_command(path or self.game, 'Nintendo Wii U', core,
                                            platform_slug='wiiu')

    def status(self):
        spec = sync_core.STANDALONE_EMULATORS['cemu']
        with patch.object(windows_emulators, 'specs', return_value={'cemu': spec}):
            return windows_emulators.status(self.settings)[0]

    def test_configuration_order_and_read_only_status(self):
        app = self.home / 'Roaming/Cemu'
        self.assertEqual(cemu_saves.install_for(self.exe).settings_file, app / 'settings.xml')
        self.assertFalse(app.exists())
        write(self.exe.parent / 'settings.xml', '<content/>')
        self.assertEqual(cemu_saves.install_for(self.exe).config_dir, self.exe.parent)
        self.portable.mkdir()
        row = self.status()
        self.assertEqual(Path(row['settings_file']), self.xml)
        self.assertEqual(Path(row['save_directory']), self.portable / 'mlc01/usr/save')
        self.assertEqual(list(self.portable.iterdir()), [])
        self.assertEqual([b['path'] for b in windows_emulators.scan_portable(
            'cemu', self.home)['builds']], [str(self.exe)])

    def test_standalone_selects_the_same_account_and_launch_file(self):
        write(self.xml, '<content><mlc_path>Other</mlc_path><Account>'
                        '<PersistentId>2147483650</PersistentId></Account></content>')
        original = self.xml.read_bytes()
        mlc = self.portable / 'Other'
        cemu_saves.ensure_default_account(mlc)
        cemu_saves.add_account(mlc, 'Player 2')
        rpx = write(self.home / 'Unpacked/Base/code/demo.rpx')
        write(self.home / 'Unpacked/DLC/code/other.rpx')
        for path, actual in ((self.game, self.game), (rpx.parents[2], rpx)):
            cmd, error = self.launch(path)
            self.assertIsNone(error)
            self.assertEqual(cmd, [str(self.exe), '-m', str(mlc), '-a', '80000002',
                                   '-f', '-g', str(actual)])
        with patch.object(profiles, 'cemu_account', return_value=cemu_saves.MIN_ACCOUNT):
            self.assertIn('80000001', self.launch()[0])
        with patch.object(profiles, 'cemu_account', return_value={'error': 'Unmapped'}):
            self.assertEqual(self.launch(), (None, 'Unmapped'))
        self.assertEqual(self.xml.read_bytes(), original)

    def test_invalid_xml_legacy_override_and_missing_drive_never_use_appdata(self):
        write(self.xml, '<content>')
        self.assertTrue(self.status()['path_error'])
        self.assertIsNone(self.launch()[0])
        write(self.xml, '<content/>')
        self.options['Emulators', 'cemu_data_dir'] = str(self.home)
        row = self.status()
        self.assertEqual(row['legacy_data_directory'], str(self.home))
        self.assertEqual(row['custom_data_directory'], '')
        self.assertIsNone(self.launch()[0])
        del self.options['Emulators', 'cemu_data_dir']
        missing = self.home / 'Unplugged'
        self.options['Emulators', 'cemu_mlc_dir'] = str(missing)
        self.assertIsNone(self.launch()[0])
        self.assertFalse(missing.exists())
        self.assertFalse((self.home / 'Roaming').exists())
        self.assertFalse((self.portable / 'mlc01').exists())

    def test_libretro_launch_is_independent_of_standalone_xml(self):
        write(self.xml, '<broken')
        ra = self.ra
        folder = self.home / 'RA'
        ra.retroarch_executable = str(write(folder / 'retroarch.exe'))
        ra.cores_dir = folder / 'cores'
        dll = write(ra.cores_dir / 'cemu_libretro.dll')
        self.options['CoreOverrides', 'wiiu'] = 'cemu'
        cfg = write(folder / 'retroarch.cfg', 'sort_savefiles_by_content_enable = "true"\n')
        ra.save_dirs = {'saves': self.home / 'Save', 'states': self.home / 'Save/States'}
        rpx = write(self.home / 'Game/code/main.rpx')
        cmd, error = self.launch(rpx.parents[1], 'cemu')
        self.assertIsNone(error)
        self.assertEqual(cmd[:4], [ra.retroarch_executable, '-L', str(dll), str(rpx)])
        self.assertIn(str(cfg), cmd)
        self.assertNotIn('-m', cmd)
        self.assertNotIn('-a', cmd)
        self.assertIn(str(ra.save_dirs['saves']),
                      Path(cmd[cmd.index('--appendconfig') + 1]).read_text('utf-8'))
        for mode in ('core', 'flat'):
            with patch.object(ra, 'get_save_subdir_mode', return_value=mode):
                inst, pid = windows_cemu.core_target(ra, rpx, True)
                self.assertEqual(inst.mlc, self.home / 'Save/Cemu/mlc01')
                self.assertEqual(pid, cemu_saves.MIN_ACCOUNT)

    def test_exact_process_names_and_renamed_build(self):
        self.options['Emulators', 'cemu_path'] = r'D:\Kit\Player.exe'
        self.options['RetroArch', 'custom_path'] = r'E:\RA\custom.exe'
        apps = [('CEMU.EXE', None), ('CemuUpdater.exe', None), ('RetroArch.exe', None),
                ('Player.exe', r'd:\kit\PLAYER.EXE'), ('custom.exe', r'E:\RA\custom.exe')]
        procs = [SimpleNamespace(info={'pid': i, 'name': n, 'exe': p})
                 for i, (n, p) in enumerate(apps)]
        with patch('psutil.process_iter', return_value=procs):
            self.assertEqual(windows_emulators.pids('cemu'), [0, 3])
            self.assertEqual(windows_emulators.pids('retroarch', self.settings), [2, 4])
            self.assertTrue(self.ra.emulator_process_running())


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    unittest.main()
