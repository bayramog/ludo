"""Exercise the Windows launch pipeline without starting a real emulator."""
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import (  # noqa: E402
    profiles, ryujinx, switch_emulators, sync_core, windows_emulators, windows_switch)


class SwitchLaunch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.rom = self.root / 'Örnek A.nsp'
        self.rom.touch()
        self.options = {}
        for key in switch_emulators.KEYS:
            exe = self.root / 'bin' / (key + '.exe')
            exe.parent.mkdir(exist_ok=True)
            exe.touch()
            self.options[key + '_path'] = str(exe)
        self.ra = sync_core.RetroArchInterface.__new__(sync_core.RetroArchInterface)
        self.ra.settings = SimpleNamespace(get=lambda section, key, default='':
                                           self.options.get(key, default))
        self.ra.refresh_ryujinx_add_ons = lambda: False
        for ctx in (
                patch.dict(os.environ, APPDATA=str(self.root / 'AppData')),
                patch.object(switch_emulators, 'IS_WINDOWS', True),
                patch.object(sync_core, 'IS_WINDOWS', True),
                patch.object(switch_emulators, '_shared_settings', return_value=self.ra.settings),
                patch.object(profiles, 'profiles_in_use', return_value=False)):
            ctx.start()
            self.addCleanup(ctx.stop)

    def launch(self, key):
        self.options['switch_emulator'] = key
        status = self.ra.standalone_emulator_status('Nintendo Switch', 'switch')
        self.assertEqual(status['key'], key)
        self.assertTrue(status['installed'])
        return self.ra.build_standalone_launch_command(
            self.rom, key, sync_core.STANDALONE_EMULATORS[key], status['executable'])

    def test_eden_uses_its_own_config_and_account(self):
        exe = self.options['eden_path']
        data = self.root / 'bin' / 'user'
        config = data / 'config' / 'qt-config.ini'
        config.parent.mkdir(parents=True)
        redirected = self.root / 'Harici Kayıt'
        redirected.mkdir()
        config.write_text(f'[Data%20Storage]\nsave_directory="{redirected.as_posix()}"\n',
                          encoding='utf-8')
        with patch.object(windows_emulators, 'specs', return_value=sync_core.STANDALONE_EMULATORS), \
                patch.object(windows_emulators, 'candidates', return_value=()):
            status = {row['key']: row for row in windows_emulators.status(self.ra.settings)}
        self.assertEqual(Path(status['eden']['save_directory']), redirected / 'user' / 'save')
        self.assertEqual(self.launch('eden'), [exe, '-f', '-g', str(self.rom)])
        with patch.object(profiles, 'profiles_in_use', return_value=True), \
                patch.object(profiles, 'eden_launch_index', return_value=1) as index:
            self.assertEqual(self.launch('eden'), [exe, '-u', '1', '-f', '-g', str(self.rom)])
            index.assert_called_once_with(data)
            index.return_value = None
            with self.assertRaises(ValueError):
                self.launch('eden')
        redirected.rmdir()
        with self.assertRaises(ValueError):
            self.launch('eden')

    def test_ryujinx_custom_root_and_unique_name(self):
        exe = self.options['ryujinx_path']
        folder = self.root / 'Kişisel veri'
        self.options['ryujinx_data_dir'] = str(folder)
        with self.assertRaises(ValueError):
            self.launch('ryujinx')
        file = folder / 'system' / 'Profiles.json'
        file.parent.mkdir(parents=True)
        player = {'name': 'Player 2', 'user_id': 'a' * 32}
        file.write_text(json.dumps({'profiles': [player]}), encoding='utf-8')
        prefix = [exe, '-r', str(folder)]
        self.assertEqual(self.launch('ryujinx'), prefix + ['-f', str(self.rom)])
        with patch.object(profiles, 'profiles_in_use', return_value=True), \
                patch.object(profiles, 'ryujinx_user', return_value=player):
            self.assertEqual(self.launch('ryujinx'), prefix + ['-p', 'Player 2', '-f', str(self.rom)])
            duplicate = dict(player, user_id=ryujinx.DEFAULT_USER)
            file.write_text(json.dumps({'profiles': [player, duplicate]}), encoding='utf-8')
            with self.assertRaises(ValueError):
                self.launch('ryujinx')

    def test_process_names_and_pinned_build(self):
        self.options['eden_path'] = r'D:\Kişisel\build.exe'
        processes = [SimpleNamespace(info={'pid': i, 'name': name, 'exe': file})
                     for i, (name, file) in enumerate((
                         ('EDEN.EXE', None), ('build.exe', r'd:\Kişisel\BUILD.EXE'),
                         ('build.exe', r'C:\Other\build.exe'), ('ryubing.EXE', None),
                         ('Kenji-NX.exe', None), ('ryujinx.exe.bak', None), (None, None)))]
        with patch('psutil.process_iter', return_value=processes):
            self.assertEqual(windows_switch.pids('eden'), [0, 1])
            self.assertEqual(windows_switch.pids('ryujinx'), [3, 4])


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    unittest.main()
