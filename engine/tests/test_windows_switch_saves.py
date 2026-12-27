"""Windows Switch data selection and restores. No emulator or host profiles needed."""
import json
import os
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import (  # noqa: E402
    eden_config, eden_users, emulator_saves as saves, profiles, ryujinx, switch_emulators)

GAME = '0100152000022000'
OTHER = '0100000000010000'
SECOND = 'abcdef0123456789' * 2


def write_save(path, body=b'local'):
    path.mkdir(parents=True, exist_ok=True)
    (path / 'save.dat').write_bytes(body)
    return path


class SwitchSaves(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.roaming = self.home / 'AppData' / 'Roaming'
        self.tools = self.home / 'External SSD' / 'Özel dizin'
        self.tools.mkdir(parents=True)
        self.eden = self.tools / 'user'
        self.ryu = self.tools / 'portable'
        self.ini = self.eden / 'config' / 'qt-config.ini'
        self.settings = {}
        for key in switch_emulators.KEYS:
            (self.tools / f'{key}.exe').touch()

        def executable(key, settings=None):
            return str(self.tools / f'{key}.exe')

        def setting(key, settings=None):
            return self.settings.get(key, '')

        for context in (
                patch.dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                           APPDATA=str(self.roaming)),
                patch.object(switch_emulators, 'IS_WINDOWS', True),
                patch.object(switch_emulators, 'executable', executable),
                patch.object(switch_emulators, 'setting', setting),
                patch.object(profiles, 'profiles_in_use', return_value=False),
                patch.object(saves, 'eden_is_running', return_value=False),
                patch.object(saves, 'ryujinx_is_running', return_value=False)):
            context.start()
            self.addCleanup(context.stop)

    def restore(self):
        archive = self.home / 'save.zip'
        with zipfile.ZipFile(archive, 'w') as z:
            z.writestr(f'{GAME}/save.dat', b'restored')
        saves.unpack_save(archive, GAME, backup_dir=self.home / 'backups')

    def test_install_and_portable_roots_do_not_mix(self):
        eden, ryu = self.roaming / 'eden', self.roaming / 'Ryujinx'
        for base in (eden, ryu):
            base.mkdir(parents=True)
        self.assertEqual(saves.eden_data_dirs(), [eden])
        self.assertEqual(ryujinx.data_dir(), ryu)
        self.eden.mkdir()
        self.ryu.mkdir()
        self.assertEqual(saves.eden_data_dirs(), [self.eden])
        self.assertEqual(ryujinx.data_dir(), self.ryu)
        self.assertEqual(saves.eden_data_dirs(eden), [])
        # An old Ludo override cannot make Eden use another install or
        # make Ryujinx's -r take priority for the default Roaming directory.
        self.settings.update(eden_data_dir=str(eden), ryujinx_data_dir=str(ryu))
        self.assertEqual(saves.eden_data_dirs(), [])
        self.assertIsNone(saves.eden_install_data_dir())
        self.assertIsNone(ryujinx.data_dir())
        self.settings.clear()
        with patch.object(switch_emulators, 'executable', return_value=''):
            self.assertEqual(saves.eden_data_dirs(), [])
            self.assertIsNone(ryujinx.data_dir())

    def test_missing_selected_executable_does_not_switch(self):
        self.settings['switch_emulator'] = 'ryujinx'
        self.eden.mkdir()
        self.ryu.mkdir()
        with patch.object(switch_emulators, 'executable', side_effect=lambda key, settings=None:
                          str(self.tools / 'eden.exe') if key == 'eden' else ''):
            self.assertEqual(switch_emulators.active(), 'ryujinx')
            self.assertEqual(saves.switch_data_dirs(), [])
            self.assertIsNone(saves.switch_install_data_dir())
            self.assertIsNone(saves.switch_restore_dir(GAME))
            with patch.object(switch_emulators, 'IS_WINDOWS', False):
                self.assertEqual(switch_emulators.active(), 'eden')

    def test_eden_redirected_storage_and_both_layouts(self):
        nand = self.home / 'Other drive' / 'system data'
        storage = self.home / 'Cloud saves, özel'
        for folder in (nand, storage, self.ini.parent):
            folder.mkdir(parents=True)
        self.ini.write_text(
            '[System]\ncurrent_user\\default=false\ncurrent_user=1\n'
            '[Data%20Storage]\nnand_directory\\default=true\n'
            f'nand_directory="{nand.as_posix()}"\nsave_directory="{storage.as_posix()}"\n',
            encoding='utf-8-sig')
        self.assertEqual(eden_config.config_path(), self.ini)
        eden_users.create_default(self.eden)
        eden_users.add(self.eden, 'Player 2', SECOND)
        first, second = eden_users.users(self.eden)
        self.assertTrue(eden_users.profiles_file(self.eden).is_relative_to(nand))
        self.assertEqual(saves.eden_firmware_dir(create=True),
                         nand / 'system' / 'Contents' / 'registered')
        root = storage / 'user' / 'save'
        legacy = root / ('0' * 16)
        theirs = write_save(legacy / first['save_dir'] / GAME)
        ours = write_save(legacy / second['save_dir'] / GAME)
        write_save(root / 'account' / first['uuid'] / OTHER / '0')
        write_save(self.eden / 'nand' / 'user' / 'save' / ('0' * 16) / second['save_dir'] / OTHER)
        self.assertEqual([s['path'] for s in saves.find_switch_saves()], [ours])
        self.assertEqual(saves.switch_restore_dir(OTHER), ours.parent / OTHER)
        self.assertFalse((ours.parent / OTHER).exists())
        modern = root / 'account' / SECOND / GAME / '0'
        modern.mkdir(parents=True)
        self.assertEqual(saves.find_switch_saves(), [])  # stale legacy must not reappear
        write_save(modern)
        device = write_save(root / 'device' / GAME / '0')
        self.assertEqual(saves.find_switch_saves()[0]['parts'],
                         {'account': modern, 'device': device})
        self.assertEqual(saves.switch_restore_dir(GAME, part='device'), device)
        self.restore()
        self.assertEqual((modern / 'save.dat').read_bytes(), b'restored')
        for untouched in (ours, theirs, device):
            self.assertEqual((untouched / 'save.dat').read_bytes(), b'local')
        with patch.object(profiles, 'profiles_in_use', return_value=True), \
                patch.object(profiles, 'eden_user', return_value=second):
            self.assertEqual(saves.find_switch_saves()[0]['parts'], {'account': modern})
            self.assertIsNone(saves.switch_restore_dir(GAME, part='device'))

    def test_eden_ambiguous_user_and_missing_disk(self):
        self.ini.parent.mkdir(parents=True)
        eden_users.create_default(self.eden)
        first = eden_users.users(self.eden)[0]
        target = write_save(self.eden / 'nand' / 'user' / 'save' / ('0' * 16)
                            / first['save_dir'] / GAME)
        self.assertEqual(saves.eden_restore_dir(GAME), target)
        eden_users.add(self.eden, 'Player 2')
        self.ini.write_text('[System]\ncurrent_user\\default=true\ncurrent_user=1\n',
                            encoding='utf-8')
        self.assertEqual(saves.eden_restore_dir(GAME), target)
        self.ini.write_bytes(b'\xff\xfe')
        self.assertIsNone(saves.eden_restore_dir(GAME))
        for config in ('', '[System]\ncurrent_user=8', '[System]\ncurrent_user=-1',
                       '[System]\ncurrent_user=0\n[Data Storage]\nsave_directory=missing',
                       '[System]\ncurrent_user=0\n[Data%20Storage]\nnand_directory='
                       + str(self.home / 'unmounted')):
            self.ini.write_text(config, encoding='utf-8')
            self.assertEqual(saves.find_eden_saves(), [])
            self.assertIsNone(saves.eden_restore_dir(GAME))
        self.assertFalse((self.home / 'unmounted').exists())
        self.assertIsNone(saves.eden_firmware_dir(create=True))

    def test_ryujinx_custom_root_last_opened_and_index(self):
        self.settings['switch_emulator'] = 'ryujinx'
        self.ryu.mkdir()
        data = self.home / 'External data'
        self.settings['ryujinx_data_dir'] = str(data)
        self.assertIsNone(ryujinx.data_dir())
        (data / 'system').mkdir(parents=True)
        users = [{'user_id': ryujinx.DEFAULT_USER, 'name': 'Player'},
                 {'user_id': SECOND, 'name': 'Player 2'}]
        profile_path = data / 'system' / 'Profiles.json'

        def select(value):
            profile_path.write_text(json.dumps({'profiles': users, 'last_opened': value}),
                                    encoding='utf-8-sig')

        def account_save(number, user):
            folder = data / 'bis' / 'user' / 'save' / f'{number:016x}'
            write_save(folder / '0')
            extra = bytearray(0x40)
            struct.pack_into('<QQQ', extra, 0, int(GAME, 16),
                             int(user[:16], 16), int(user[16:], 16))
            extra[0x20] = 1
            (folder / 'ExtraData0').write_bytes(extra)
            return folder / '0'

        select(SECOND.upper())
        first = account_save(1, ryujinx.DEFAULT_USER)
        second = account_save(2, SECOND)
        # A copied backup directory and metadata left without either save
        # slot cannot be treated as additional emulator-indexed saves.
        copied = account_save(3, SECOND)
        copied.parent.rename(copied.parent.with_name('backup'))
        orphan = account_save(4, SECOND)
        (orphan / 'save.dat').unlink()
        orphan.rmdir()
        self.assertEqual(ryujinx.data_dir(), data)
        self.assertEqual([s['path'] for s in saves.find_switch_saves()], [second])
        self.assertEqual(saves.switch_restore_dir(GAME), second)
        self.assertIsNone(saves.switch_restore_dir(OTHER))
        self.restore()
        self.assertEqual((first / 'save.dat').read_bytes(), b'local')
        self.assertEqual((second / 'save.dat').read_bytes(), b'restored')
        for missing in ('', 'ff' * 16):
            select(missing)
            self.assertIsNone(ryujinx.current_user(data))
            self.assertEqual(saves.find_switch_saves(), [])
            self.assertIsNone(saves.switch_restore_dir(GAME))
        users[1]['name'] = users[0]['name']
        select(SECOND)
        self.assertEqual(ryujinx.launch_user_args(data, SECOND), [])
        profile_path.unlink()
        self.assertIsNone(saves.switch_restore_dir(GAME))
        self.assertFalse(orphan.exists())
        self.assertEqual(list(self.ryu.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
