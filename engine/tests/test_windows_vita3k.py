"""Windows Vita3K launch, user mapping and isolated per-game restore."""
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

from romm_sync_engine import (sigil_saves as sigil, sync_core, windows_emulators as win,
                              windows_vita3k as vita)

GAME, OTHER = 'PCSG00163', 'PCSB00001'
real_pids = win.pids


def write(path, data=b'x'):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode() if isinstance(data, str) else data)
    return path


def sfo(title=GAME, slot=None, category='gd'):
    fields = {'TITLE_ID': title, 'CATEGORY': category}
    if slot:
        fields['INSTALL_DIR_SAVEDATA'] = slot
    keys, values, entries = b'', b'', b''
    for key, value in fields.items():
        raw = value.encode() + b'\0'
        entries += struct.pack('<HHIII', len(keys), 0x0204, len(raw), len(raw), len(values))
        keys += key.encode() + b'\0'
        values += raw
    at = 20 + len(entries)
    return struct.pack('<4sIIII', b'\0PSF', 0x101, at, at + len(keys), len(fields)) + entries + keys + values


def archive(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


class Settings(dict):
    def get(self, section, key, default=''):
        return super().get((section, key), default)


class VitaWindows(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name).resolve()
        self.exe = write(root / 'Vita İzmir 東京/renamed.exe')
        self.fs = root / 'Vita Data'
        self.cfg = write(self.exe.parent / 'config.yml',
                         f"\ufeffpref-path: '{self.fs}' # selected\nuser-id: '01'\n")
        self.firmware = write(self.fs / 'vs0/sys/external/module')
        self.user = self.fs / 'ux0/user'
        for uid in ('00', '01'):
            write(self.user / uid / 'user.xml', f'<user id="{uid}"/>')
        self.save = write(self.user / '01/savedata' / GAME / 'SYS.bin', b'old')
        self.other_user = write(self.user / '00/savedata' / GAME / 'SYS.bin', b'other')
        self.other_game = write(self.user / '01/savedata' / OTHER / 'SYS.bin', b'other')
        self.source = write(root / 'Game 名.vpk', archive({'eboot.bin': b'game',
                                                         'sce_sys/param.sfo': sfo()}))
        self.cloud = archive({GAME + '/SYS.bin': b'cloud'})
        self.ra = ra = sync_core.RetroArchInterface.__new__(sync_core.RetroArchInterface)
        self.m = m = sync_core.AutoSyncManager.__new__(sync_core.AutoSyncManager)
        self.settings = ra.settings = m.settings = Settings()
        self.settings['Emulators', 'vita3k_path'] = str(self.exe)
        ra.retroarch_executable = ''
        ra.bios_manager = Mock(system_dir=root / 'bios')
        m.retroarch = ra
        m.is_retroarch_running = lambda: False
        m.get_games = lambda: [{'rom_id': 7, 'is_downloaded': True, 'platform_slug': 'psvita',
                                'local_path': str(self.source)}]
        m.log = Mock()
        self.client = m.romm_client = Mock()
        for ctx in (patch.object(sync_core, 'IS_WINDOWS', True),
                    patch.dict(sync_core.OPTIONAL_STANDALONE_EMULATORS, vita3k=vita.SPEC),
                    patch.object(sync_core, 'cache_dir', return_value=root / 'cache'),
                    patch.dict(os.environ, APPDATA=str(root / 'Roaming')),
                    patch.object(win, 'pids', return_value=[]),
                    patch.object(vita.profiles, 'profiles_in_use', return_value=False)):
            ctx.start()
            self.addCleanup(ctx.stop)

    def play(self, source=None):
        return self.ra.build_launch_command(str(source or self.source), 'PS Vita',
                                            platform_slug='psvita')

    def restore(self, data=None):
        return self.m._restore_folder_save({'rom_id': 7, '_data': data or self.cloud}, None, None)

    def download(self, action):
        def fetch(sid, kind, dest, **kwargs):
            self.assertIsNone(kwargs['device_id'])
            dest.write_bytes(self.cloud)
            action()
            return True
        self.client.download_save_by_id.side_effect = fetch
        return self.m._restore_folder_save({'rom_id': 7, 'save_id': 4}, 'device', 'session')

    def installed(self, title=GAME):
        app = self.fs / 'ux0/app' / GAME
        write(app / 'eboot.bin')
        write(app / 'sce_sys/param.sfo', sfo(title))
        return app

    def test_first_install_and_repeat_are_different(self):
        config = self.cfg.read_bytes()
        cmd = [str(self.exe), '-w', '-f', '-c', str(self.cfg), '-F']
        self.assertEqual(self.play(), (cmd + [str(self.source)], None))
        self.installed()
        self.assertEqual(self.play(), (cmd + ['-r', GAME], None))
        self.assertEqual(self.cfg.read_bytes(), config)
        self.assertFalse(vita.SPEC['covers']('PlayStation Portable', 'psp'))

    def test_folder_and_zip_with_inner_game(self):
        game = self.root / 'unpacked'
        write(game / 'eboot.bin')
        write(game / 'sce_sys/param.sfo', sfo())
        self.assertEqual(self.play(game / 'eboot.bin')[0][-1], str(game))
        package = write(self.root / 'backup.zip', archive({GAME + '/eboot.bin': b'game',
                                                           GAME + '/sce_sys/param.sfo': sfo()}))
        self.assertEqual(self.play(package)[0][-1], str(package))

    def test_no_pkg_update_bad_zip_or_filename_guess(self):
        self.assertIn('.pkg', self.play(write(self.root / 'demo.pkg'))[1])
        self.assertIsNone(self.play(write(self.root / 'bad.zip'))[0])
        for raw in (sfo(category='gp'), sfo('../foobar'), b''):
            source = write(self.root / f'{GAME}.zip', archive({'eboot.bin': b'x',
                                                               'sce_sys/param.sfo': raw}))
            self.assertIsNone(self.play(source)[0])

    def test_incomplete_or_wrong_installed_game_never_reinstalled(self):
        app = self.installed(OTHER)
        self.assertIsNone(self.play()[0])
        (app / 'eboot.bin').unlink()
        self.assertIsNone(self.play()[0])
        self.assertFalse(self.restore())

    def test_portable_overrides_existing_pref_and_roaming(self):
        folder = self.exe.parent / 'portable'
        write(folder / 'config.yml', self.cfg.read_bytes())
        write(folder / 'fs/ux0/user/01/user.xml', '<user id="01"/>')
        self.assertEqual(win.data_dir('vita3k', self.exe, self.settings), folder / 'fs')
        self.assertEqual(vita.snapshot(self.m, 7).folder, folder / 'fs/ux0/user/01/savedata' / GAME)
        self.settings['Emulators', 'vita3k_data_dir'] = str(self.fs)
        self.assertIsNone(self.play()[0])

    def test_default_roaming_and_detached_pref(self):
        write(self.cfg, 'pref-path: ""\nuser-id: 00\n')
        root = self.root / 'Roaming/Vita3K/Vita3K'
        write(root / 'ux0/user/00/user.xml', '<user id="00"/>')
        self.assertEqual(vita.snapshot(self.m, 7).inst.root, root)
        write(self.cfg, f'pref-path: "{(self.root / "Gone").as_posix()}"\n')
        self.assertFalse(self.restore())
        self.assertFalse((self.root / 'Gone').exists())

    def test_retrobat_redirected_data_and_stale_config(self):
        root = self.root / 'RetroBat'
        write(root / 'retrobat.exe')
        (root / 'saves').mkdir()
        exe = write(root / 'emulators/vita3k/Vita3K.exe')
        self.ra.retroarch_executable = str(write(root / 'emulators/retroarch/retroarch.exe'))
        del self.settings['Emulators', 'vita3k_path']
        write(exe.parent / 'config.yml', self.cfg.read_bytes())
        self.assertIsNone(self.play()[0])
        write(root / 'emulationstation/.emulationstation/es_settings.cfg',
              '<config><string name="psvita[&quot;Game 名.vpk&quot;].vita3k_pref_path" '
              f'value="{self.fs.as_posix()}"/></config>')
        self.assertEqual(self.play()[0][0], str(exe))
        self.assertEqual(vita.snapshot(self.m, 7).folder, self.save.parent)
        write(exe.parent / 'portable/config.yml', self.cfg.read_bytes())
        self.assertIsNone(self.play()[0])

    def test_retrobat_relative_path_and_unrelated_roaming_profile(self):
        root = self.root / 'RetroBat'
        write(root / 'retrobat.exe')
        exe = write(root / 'emulators/vita3k/Vita3K.exe')
        self.settings['Emulators', 'vita3k_path'] = str(exe)
        drive = root / 'saves/psvita/vita3k'
        write(drive / 'ux0/user/00/user.xml', '<user id="00"/>')
        write(drive / 'vs0/sys/firmware')
        cfg = write(exe.parent / 'config.yml',
                    'pref-path: .\\..\\..\\saves\\psvita\\vita3k\\\nuser-id: 00\n')
        self.assertEqual(self.play()[0][4], str(cfg))
        self.assertEqual(vita.snapshot(self.m, 7).inst.root, drive)
        other = self.root / 'Roaming/Vita3K/Vita3K'
        write(other / 'ux0/user/00/user.xml', '<user id="00"/>')
        write(cfg, f'pref-path: {other}\nuser-id: 00\n')
        self.assertIsNone(self.play()[0])
        self.assertFalse(self.download(lambda: None))
        self.client.download_save_by_id.assert_not_called()
        self.assertFalse((other / 'ux0/user/00/savedata').exists())

    def test_malformed_preferences_do_not_fall_back_to_roaming(self):
        write(self.root / 'Roaming/Vita3K/Vita3K/ux0/user/01/user.xml', '<user id="01"/>')
        for line in ('pref-path: D:relative', 'pref-path: "bad', 'pref-path: !unsupported',
                     '   pref-path: unknown'):
            write(self.cfg, line + '\nuser-id: 01\n')
            self.assertFalse(self.restore())

    def test_missing_firmware_stops_or_uses_the_same_configuration(self):
        self.firmware.unlink()
        self.firmware.parent.rmdir()
        self.firmware.parent.parent.rmdir()
        self.assertIn('firmware', self.play()[1])
        pup = write(self.root / 'bios/vita3k/PSP2UPDAT.PUP')
        with patch.object(vita.vita, '_MAIN_SIZE', 0), \
                patch.object(vita.subprocess, 'run', return_value=Mock(returncode=0)) as run:
            self.assertIsNone(self.play()[0])
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][-2:], ['--firmware', str(pup)])
            self.assertIn(str(self.cfg), run.call_args.args[0])
            run.side_effect = lambda *a, **k: (write(self.firmware), Mock(returncode=0))[1]
            self.assertIsNotNone(self.play()[0])
            self.play()
            self.assertEqual(run.call_count, 2)

    def test_two_firmware_packages_named_like_the_console_update(self):
        self.firmware.unlink()
        self.firmware.parent.rmdir()
        self.firmware.parent.parent.rmdir()
        fonts = write(self.root / 'bios/PSP2UPDAT.PUP', b'font')
        console = write(self.root / 'bios/PSVUPDAT.PUP', b'console')
        calls = []

        def install(argv, **kwargs):
            calls.append(Path(argv[-1]))
            write(self.firmware if calls[-1] == console else self.fs / 'sa0/font')
            return Mock(returncode=0)

        with patch.object(vita.vita, '_MAIN_SIZE', 5), patch.object(vita.subprocess, 'run', install):
            self.assertIsNotNone(self.play()[0])
            self.assertIsNotNone(self.play()[0])
            self.assertEqual(calls, [fonts, console])

    def test_retrobat_references_require_an_installed_matching_game(self):
        marker = write(self.root / f'Demo [{GAME}].psvita', '# RetroBat')
        playlist = write(self.root / 'Demo.m3u', '# note\n\n' + GAME)
        self.assertIsNone(self.play(marker)[0])
        self.installed()
        for path in (marker, playlist):
            self.assertEqual(self.play(path)[0][-2:], ['-r', GAME])
            self.source = path
            self.assertEqual(vita.snapshot(self.m, 7).folder, self.save.parent)
        self.installed(OTHER)
        self.assertIsNone(self.play(marker)[0])
        write(playlist, '../danger')
        self.assertIsNone(self.play(playlist)[0])

    def test_detached_build_and_core_choice(self):
        self.settings['CoreOverrides', 'vita'] = 'vita3k'
        self.assertEqual(self.ra.standalone_emulator_status('PS Vita'), {})
        self.assertIsNone(vita.snapshot(self.m, 7))
        self.settings['CoreOverrides', 'vita'] = 'standalone:vita3k'
        self.exe.unlink()
        with patch.object(win, 'candidates', side_effect=AssertionError):
            self.assertIsNone(self.play()[0])
            self.assertFalse(self.restore())

    def test_no_silent_switch_to_user_00(self):
        for text in ('', 'user-id: 02', 'user-id: 01\nuser-id: 00', 'user-id: ../00'):
            write(self.cfg, f"pref-path: '{self.fs}'\n{text}\n")
            self.assertFalse(self.download(lambda: None))
        self.client.download_save_by_id.assert_not_called()
        self.assertEqual(self.other_user.read_bytes(), b'other')

    def test_profiles_require_a_matching_user(self):
        vita.profiles.profiles_in_use.return_value = True
        self.assertIsNone(self.play()[0])
        self.settings['Emulators', 'vita3k_user'] = '00'
        self.assertFalse(self.restore())
        self.settings['Emulators', 'vita3k_user'] = '01'
        self.assertIsNotNone(self.play()[0])
        write(self.user / '01/user.xml', '<user id="00"/>')
        self.assertFalse(self.restore())

    def test_renamed_process_blocks_launch_and_sync(self):
        proc = Mock(info={'pid': 17, 'exe': None, 'name': self.exe.name.upper()})
        with patch('psutil.process_iter', return_value=[proc]):
            self.assertEqual(real_pids('vita3k', self.settings), [17])
        win.pids.return_value = [17]
        self.assertIsNone(self.play()[0])
        self.assertFalse(self.restore())

    def test_revalidate_after_download(self):
        for action in (lambda: write(self.save, b'new play'),
                       lambda: write(self.cfg, f"pref-path: '{self.fs}'\nuser-id: 00\n"),
                       lambda: self.settings.update({('CoreOverrides', 'psvita'): 'vita3k'})):
            self.assertFalse(self.download(action))
        self.client.confirm_save_downloaded.assert_not_called()
        self.assertEqual(self.save.read_bytes(), b'new play')
        self.assertEqual(self.other_user.read_bytes(), b'other')

    def test_link_in_save_tree_is_not_followed(self):
        os.link(self.other_user, self.save.parent / 'another')
        self.assertFalse(self.download(lambda: None))
        self.client.download_save_by_id.assert_not_called()

    def test_foreign_and_malformed_archives_are_rejected(self):
        for extra in (OTHER + '/SYS.bin', GAME + '/../escape', GAME + '/a:ads',
                      GAME + '/dir!x', GAME + '/NUL', GAME + '/sys.BIN'):
            # Windows normalizes backslashes when writing a ZipInfo. Put one
            # in both raw headers only after the archive has been serialized.
            data = archive({GAME + '/SYS.bin': b'new', extra: b'x'})
            if extra.endswith('/dir!x'):
                self.assertEqual(data.count(b'/dir!x'), 2)
                data = data.replace(b'/dir!x', b'/dir\\x')
            with self.subTest(extra=extra), patch.object(sigil, 'restore') as restore:
                self.assertFalse(self.restore(data))
                restore.assert_not_called()
        self.assertEqual(self.save.read_bytes(), b'old')

    def test_non_default_save_id_and_changed_upload(self):
        write(self.source, archive({'eboot.bin': b'game', 'sce_sys/param.sfo': sfo(slot='SHARED01')}))
        path = write(self.save.parent.parent / 'SHARED01/SYS.bin', b'shared')
        with patch.object(sigil, 'available', return_value=True), \
                patch.object(sigil, 'collect', side_effect=self.collect):
            row, = self.m._vita_units()
            self.assertEqual(row[-1], [path.parent])
            with zipfile.ZipFile(row[3](self.root / 'send.zip')) as z:
                self.assertEqual(z.namelist(), ['SHARED01/SYS.bin'])
            write(path, b'changed')
            with self.assertRaises(ValueError):
                row[3](self.root / 'later.zip')

    def collect(self, game, layout, disc, root, *, game_ids, profile):
        self.assertEqual((layout, game_ids, profile), ('vita3k', [game.save_id], '01'))
        parent = Path(root) / 'ux0/user/01/savedata'
        self.assertEqual([p.name for p in parent.iterdir()], [game.save_id])
        local = (parent / game.save_id / 'SYS.bin').read_bytes()
        return Mock(data=archive({game.save_id + '/SYS.bin': local}))

    def stage(self, data, game, layout, disc, root, *, game_ids, profile, overwrite_local):
        self.assertEqual((profile, game_ids, overwrite_local), ('01', [GAME], True))
        self.client.confirm_save_downloaded.assert_not_called()
        self.assertEqual(self.save.read_bytes(), b'old')
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            write(Path(root) / 'ux0/user/01/savedata' / GAME / 'SYS.bin', z.read(GAME + '/SYS.bin'))

    def test_replaced_save_backed_up_before_confirmation(self):
        with patch.object(sigil, 'collect', side_effect=self.collect), \
                patch.object(sigil, 'restore', side_effect=self.stage):
            self.assertTrue(self.download(lambda: None), self.m.log.call_args)
        self.client.confirm_save_downloaded.assert_called_once()
        backup, = (self.root / 'cache/save_backups/psvita/01').glob('*.zip')
        with zipfile.ZipFile(backup) as z:
            self.assertEqual(z.read(GAME + '/SYS.bin'), b'old')
        self.assertEqual(self.save.read_bytes(), b'cloud')
        self.assertEqual(self.other_game.read_bytes(), b'other')
        self.assertEqual(self.other_user.read_bytes(), b'other')

    def test_failed_publish_restores_old_data(self):
        rename = Path.rename

        def locked(src, dest):
            if src.name == GAME and dest == self.save.parent:
                raise PermissionError('locked')
            return rename(src, dest)

        with patch.object(sigil, 'collect', side_effect=self.collect), \
                patch.object(sigil, 'restore', side_effect=self.stage) as stage, \
                patch.object(Path, 'rename', locked):
            self.assertFalse(self.download(lambda: None))
            stage.assert_called_once()
        self.assertEqual(self.save.read_bytes(), b'old')
        self.client.confirm_save_downloaded.assert_not_called()

    @unittest.skipUnless(sigil.available(), 'native Sigil required')
    def test_native_round_trip(self):
        row, = self.m._vita_units()
        original = row[3](self.root / 'original.zip').read_bytes()
        self.assertTrue(self.restore(), self.m.log.call_args)
        self.assertEqual(self.save.read_bytes(), b'cloud')
        self.assertTrue(self.restore(original))
        self.assertEqual(self.save.read_bytes(), b'old')
        self.assertEqual(self.other_game.read_bytes(), b'other')
        self.assertEqual(self.other_user.read_bytes(), b'other')


if __name__ == '__main__':
    unittest.main()
