"""Isolated Windows xemu machine, disc, file locking and title-save tests."""
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from romm_sync_engine import (sigil_saves as sigil, sync_core, windows_emulators as win,
                              windows_xemu as wx, xbox_saves)
import test_xbox_saves as fixture

GAME, OTHER = fixture.GAME, fixture.OTHER
SLOT = '123456789ABC/Save.dat'
pids = win.pids


def write(path, data=b'x'):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode() if isinstance(data, str) else data)
    return path


def archive(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        for name, content in entries.items():
            z.writestr(name, content)
    return buf.getvalue()


class Settings(dict):
    def get(self, section, key, default=''):
        return super().get((section, key), default)


class WindowsXemu(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name).resolve()
        self.exe = write(root / 'Portable İzmir 東京/console.exe')
        self.disc = write(root / 'Games/Demo.xiso.iso', b'disc')
        self.image = write(self.exe.parent / 'My HDD.qcow2', b'abcdefghij')
        self.boot = write(self.exe.parent / 'mcpx_1.0.bin')
        self.flash = write(self.exe.parent / 'Complex_4627.bin')
        self.eeprom = write(self.exe.parent / 'eeprom.bin')
        self.config = write(self.exe.parent / 'xemu.toml',
                            "\ufeff[sys.files]\nhdd_path = 'My HDD.qcow2'\n"
                            "bootrom_path = 'mcpx_1.0.bin'\nflashrom_path = 'Complex_4627.bin'\n")
        self.ra = ra = sync_core.RetroArchInterface.__new__(sync_core.RetroArchInterface)
        self.m = m = sync_core.AutoSyncManager.__new__(sync_core.AutoSyncManager)
        self.settings = ra.settings = m.settings = Settings()
        self.settings['Emulators', 'xemu_path'] = str(self.exe)
        ra.retroarch_executable = ''
        m.retroarch = ra
        m.is_retroarch_running = lambda: False
        m.get_games = lambda: [{'rom_id': 7, 'platform_slug': 'xbox', 'is_downloaded': True,
                                'local_path': str(self.disc)}]
        m._disc_game = lambda *args: (fixture.game(GAME), self.disc)
        m.log = Mock()
        self.client = m.romm_client = Mock()
        self.cloud = archive({GAME + '/' + SLOT: b'new'})
        self.local = archive({'UDATA/' + GAME + '/' + SLOT: b'old',
                              'TDATA/' + GAME + '/title': b'local'})
        for ctx in (patch.object(sync_core, 'IS_WINDOWS', True),
                    patch.dict(sync_core.OPTIONAL_STANDALONE_EMULATORS, xemu=wx.SPEC),
                    patch.object(sync_core, 'cache_dir', return_value=root / 'cache'),
                    patch.dict(os.environ, APPDATA=str(root / 'Roaming')),
                    patch.object(win, 'pids', return_value=[]),
                    patch.object(wx, '_consoles', return_value=[])):
            ctx.start()
            self.addCleanup(ctx.stop)

    def play(self, path=None):
        return self.ra.build_launch_command(str(path or self.disc), 'Microsoft - Xbox',
                                            platform_slug='xbox')

    def restore(self, data=None):
        return self.m._restore_folder_save({'rom_id': 7, '_data': data or self.cloud}, None, None)

    def fetch(self, action):
        def download(sid, kind, dest, **kwargs):
            self.assertIsNone(kwargs['device_id'])
            dest.write_bytes(self.cloud)
            action()
            return True
        self.client.download_save_by_id.side_effect = download
        return self.m._restore_folder_save({'rom_id': 7, 'save_id': 4}, 'device', 'session')

    def test_portable_launch_and_disc_selection(self):
        original = self.config.read_bytes()
        write(self.disc.parent / 'large.bin', b'x' * 100)
        self.assertEqual(self.play(self.disc.parent),
                         ([str(self.exe), '-config_path', str(self.config), '-full-screen',
                           '-dvd_path', str(self.disc)], None))
        self.assertEqual(self.config.read_bytes(), original)
        self.assertEqual(win.data_dir('xemu', self.exe, self.settings), self.exe.parent)
        self.assertEqual(wx.snapshot(self.m, 7).machine.image, self.image)
        write(self.disc.parent / 'Other.iso')
        self.assertIsNone(self.play(self.disc.parent)[0])
        self.assertIsNone(self.play(self.image)[0])

    def test_roaming_and_custom_data_use_actual_settings(self):
        cfg = self.root / 'Roaming/xemu/xemu/xemu.toml'
        cfg.parent.mkdir(parents=True)
        self.config.replace(cfg)
        write(cfg.parent / 'eeprom.bin')
        self.assertEqual(self.play()[0][2], str(cfg))
        override = write(self.root / 'Manual/xemu.toml', cfg.read_bytes())
        self.settings['Emulators', 'xemu_data_dir'] = str(override.parent)
        inst = wx.installation(self.exe, self.settings)
        self.assertEqual(inst.config, override)
        self.assertEqual(inst.eeprom, cfg.parent / 'eeprom.bin')
        self.assertEqual(inst.image, self.image)
        self.settings['Emulators', 'xemu_data_dir'] = str(self.root / 'gone')
        self.assertIsNone(self.play()[0])
        self.assertFalse((self.root / 'gone').exists())

    def test_missing_pin_never_selects_another_machine(self):
        self.exe.unlink()
        with patch.object(win, 'candidates', side_effect=AssertionError):
            self.assertIsNone(self.play()[0])
            self.assertFalse(self.restore())

    def test_xbox_is_distinct_from_360_and_core_pins(self):
        self.assertFalse(wx.SPEC['covers']('Xbox 360', 'xbox360'))
        self.assertFalse(wx.SPEC['covers']('Xbox One', 'xboxone'))
        self.assertEqual(self.ra.standalone_emulator_status('Xbox')['key'], 'xemu')
        self.settings['CoreOverrides', 'xbox'] = 'xemu'
        self.assertIsNone(wx.snapshot(self.m, 7))
        self.assertEqual(self.ra.standalone_emulator_status('Xbox'), {})
        self.settings['CoreOverrides', 'xbox'] = 'standalone:xemu'
        self.assertEqual(self.play()[0][0], str(self.exe))

    def test_bad_configuration_and_missing_firmware_fail_closed(self):
        original = self.config.read_text(encoding='utf-8-sig')
        for text in ('broken', '[sys]\nfiles = 1', original.replace("'My HDD.qcow2'", '2'),
                     original.replace('My HDD.qcow2', 'D:relative')):
            write(self.config, text)
            self.assertIsNone(self.play()[0])
            self.assertFalse(self.restore())
        write(self.config, original)
        self.boot.unlink()
        self.assertIsNone(self.play()[0])
        self.assertFalse(self.boot.exists())

    def test_retrobat_redirected_saves_and_per_game_firmware(self):
        root = self.root / 'RetroBat'
        write(root / 'retrobat.exe')
        self.ra.retroarch_executable = str(write(root / 'emulators/retroarch/retroarch.exe'))
        exe = write(root / 'emulators/xemu/xemuw.exe')
        del self.settings['Emulators', 'xemu_path']
        saves = self.root / 'Other Saves'
        write(root / 'emulationstation/emulatorLauncher.cfg', f'saves={saves.as_posix()}')
        write(root / 'emulationstation/.emulationstation/es_settings.cfg',
              '<config><string name="xbox[&quot;Demo.xiso.iso&quot;].xemu_flashrom" '
              'value="alternate.bin"/></config>')
        disk = write(saves / 'xbox/xbox_hdd.qcow2')
        eeprom = write(saves / 'xbox/eeprom.bin')
        boot = write(root / 'bios/mcpx_1.0.bin')
        flash = write(root / 'bios/alternate.bin')
        config = write(exe.parent / 'xemu.toml',
                       f"[sys.files]\nhdd_path = '{disk}'\neeprom_path = '{eeprom}'\n"
                       f"bootrom_path = '{boot}'\nflashrom_path = '{flash}'\n")
        self.assertEqual(self.play()[0][0], str(exe))
        self.assertEqual(wx.snapshot(self.m, 7).machine.image, disk)
        write(config, config.read_text(encoding='utf-8').replace(str(disk), str(self.image)))
        self.assertIsNone(self.play()[0])
        self.assertFalse(self.restore())

    def test_open_drive_and_renamed_build(self):
        fake = Mock(info={'pid': 14, 'exe': None, 'name': self.exe.name.upper()})
        with patch('psutil.process_iter', return_value=[fake]):
            self.assertEqual(pids('xemu', self.settings), [14])
        win.pids.return_value = [14]
        self.assertFalse(self.restore())
        self.assertFalse(self.fetch(lambda: None))
        self.client.download_save_by_id.assert_not_called()

    def test_drive_config_and_process_rechecked_after_fetch(self):
        def swap():
            old = self.image.replace(self.image.with_suffix('.old'))
            write(self.image, old.read_bytes())
            os.utime(self.image, ns=(old.stat().st_atime_ns, old.stat().st_mtime_ns))

        for action in (swap, lambda: write(self.config, self.config.read_bytes() + b'\n'),
                       lambda: setattr(win.pids, 'return_value', [1])):
            self.assertFalse(self.fetch(action))
        self.client.confirm_save_downloaded.assert_not_called()
        self.assertEqual(self.image.read_bytes(), b'abcdefghij')

    def test_identity_mismatch_or_uninitialized_eeprom_never_downloads(self):
        self.m._disc_game = lambda *args: (
            sigil.Game(platform='xbox', title_id=OTHER, save_id=GAME), self.disc)
        self.assertFalse(self.fetch(lambda: None))
        self.eeprom.unlink()
        self.assertIsNotNone(self.play()[0])
        self.assertFalse(self.fetch(lambda: None))
        self.client.download_save_by_id.assert_not_called()
        self.assertFalse(self.eeprom.exists())

    def test_pin_change_during_download_cannot_redirect_to_a_core(self):
        self.assertFalse(self.fetch(lambda: self.settings.update({('CoreOverrides', 'xbox'): 'xemu'})))
        self.client.confirm_save_downloaded.assert_not_called()
        self.assertEqual(self.image.read_bytes(), b'abcdefghij')

    def test_hard_link_refused(self):
        os.link(self.image, self.root / 'duplicate')
        self.assertFalse(self.restore())

    def test_wrong_title_and_traversal_rejected(self):
        for extra in (OTHER + '/' + SLOT, GAME + '/../x', 'TDATA/' + OTHER + '/x',
                      GAME + '/x\\y', GAME + '/a:ads'):
            data = archive({GAME + '/' + SLOT: b'good', extra: b'bad'})
            with patch.object(sigil, 'restore') as restore:
                self.assertFalse(self.restore(data))
                restore.assert_not_called()
        self.assertFalse(self.restore(fixture.unit(GAME, {})))

    def test_upload_uses_one_game_and_rechecks_before_packing(self):
        with patch.object(sigil, 'available', return_value=True), \
                patch.object(sigil, 'collect', return_value=Mock(data=self.local)) as collect:
            row, = self.m._xbox_units()
            self.assertEqual(row[:3], ('xbox', 7, GAME.lower()))
            self.assertEqual(collect.call_args.kwargs['game_ids'], [GAME.upper()])
            self.assertEqual(collect.call_args.kwargs['options'], {'hdd_path': str(self.image)})
            path = row[3](self.root / 'upload.zip')
            with zipfile.ZipFile(path) as z:
                self.assertEqual(z.namelist(), [GAME + '/' + SLOT])
            write(self.image, b'changed')
            with self.assertRaises(ValueError):
                row[3](self.root / 'late.zip')

    def test_restore_backs_up_one_game_preserves_title_data_and_confirms(self):
        def apply(data, game, layout, disc, root, **kwargs):
            self.assertEqual(kwargs['game_ids'], [GAME.upper()])
            self.assertEqual(kwargs['options'], {'hdd_path': str(self.image)})
            self.assertEqual(layout, 'xemu')
            self.client.confirm_save_downloaded.assert_not_called()
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                self.assertEqual(z.read('TDATA/' + GAME + '/title'), b'local')
                self.assertEqual(z.read('UDATA/' + GAME + '/' + SLOT), b'new')
            kwargs['disk_writer'](os.fsencode(self.image), 1, b'new')

        with patch.object(sigil, 'collect', return_value=Mock(data=self.local)), \
                patch.object(sigil, 'restore', side_effect=apply):
            self.assertTrue(self.fetch(lambda: None))
        self.client.confirm_save_downloaded.assert_called_once()
        self.assertEqual(self.image.read_bytes(), b'anewefghij')
        backup, = (self.root / 'cache/save_backups/xbox/xemu').glob('*.zip')
        with zipfile.ZipFile(backup) as z:
            self.assertEqual(z.namelist(), [GAME + '/' + SLOT])
            self.assertEqual(z.read(GAME + '/' + SLOT), b'old')

    def test_failed_overlapping_writes_and_extension_are_undone(self):
        def fail(*args, disk_writer, **kwargs):
            disk_writer(os.fsencode(self.image), 1, b'first')
            disk_writer(os.fsencode(self.image), 2, b'second')
            disk_writer(os.fsencode(self.image), 9, b'extension')
            disk_writer(os.fsencode(self.boot), 0, b'wrong')

        with patch.object(sigil, 'collect', return_value=Mock(data=self.local)), \
                patch.object(sigil, 'restore', side_effect=fail):
            self.assertFalse(self.fetch(lambda: None))
        self.assertEqual(self.image.read_bytes(), b'abcdefghij')
        self.assertEqual(self.boot.read_bytes(), b'x')
        self.client.confirm_save_downloaded.assert_not_called()

    @unittest.skipUnless(os.name == 'nt', 'Windows share modes')
    def test_another_writer_excludes_reads_and_restores(self):
        with open(self.image, 'r+b'):
            with self.assertRaises(OSError):
                wx._open_image(self.image, False)
            with self.assertRaises(OSError):
                wx._open_image(self.image, True)
        with open(self.image, 'rb'):
            with self.assertRaises(OSError):
                wx._open_image(self.image, True)
        with wx._open_image(self.image, True):
            with self.assertRaises(OSError):
                open(self.image, 'r+b')

    @unittest.skipUnless(sigil.available(), 'native Sigil required')
    def test_real_fatx_two_games_and_revert(self):
        fixture.drive(self.image)
        fixture.put(self.image, GAME, fixture.unit(GAME, {SLOT: b'first'}))
        fixture.put(self.image, OTHER, fixture.unit(OTHER, {SLOT: b'second'}))
        self.assertTrue(self.restore(), self.m.log.call_args)
        self.assertEqual(fixture.files(self.image, GAME)[SLOT], b'new')
        self.assertEqual(fixture.files(self.image, OTHER)[SLOT], b'second')
        backup, = (self.root / 'cache/save_backups/xbox/xemu').glob('*.zip')
        self.assertTrue(self.restore(backup.read_bytes()), self.m.log.call_args)
        self.assertEqual(fixture.files(self.image, GAME)[SLOT], b'first')
        self.assertEqual(fixture.files(self.image, OTHER)[SLOT], b'second')


if __name__ == '__main__':
    unittest.main()
