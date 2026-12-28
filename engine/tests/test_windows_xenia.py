"""Isolated Windows Xenia Canary launch, inventory and restore checks."""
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

from romm_sync_engine import (sync_core, windows_emulators as win,  # noqa: E402
                              windows_xenia as wx, xenia)

GAME = '555307E5'
OTHER = '4D5307E6'
ME = 'E03000009D1F836C'
THEM = 'E030000011111111'
SHARED = '0000000000000000'
real_pids = win.pids


def write(path, data=b''):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode() if isinstance(data, str) else data)
    return path


def package(kind=0x7000, title=GAME, display='Chapter 4'):
    raw = bytearray(0xA000)
    raw[:4] = b'LIVE'
    struct.pack_into('>I', raw, 0x344, kind)
    raw[0x360:0x364] = bytes.fromhex(title)
    label = display.encode('utf-16-be')
    raw[0x411:0x411 + len(label)] = label
    return bytes(raw)


def account(root, who):
    return write(root / who / 'FFFE07D1/00010000' / who / 'Account', b'player')


def archive(files, comment=b''):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        for path, data in files.items():
            z.writestr(path, data)
        z.comment = comment
    return buf.getvalue()


class Settings(dict):
    def get(self, section, key, default=''):
        return super().get((section, key), default)


class WindowsXenia(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name).resolve()
        self.exe = write(root / 'Canary İzmir 東京/custom.exe', b'MZ')
        self.base = self.exe.parent
        self.storage = root / 'Game Storage'
        self.content = self.storage / 'Xbox Saves'
        self.conf = write(self.base / xenia.CONFIG,
                          f'\ufeff[Storage]\nstorage_root = "{self.storage.as_posix()}"\n'
                          "content_root = 'Xbox Saves' # relative\n"
                          f'[Profiles]\nlogged_profile_slot_0_xuid = "{ME.lower()}"\n')
        self.account = account(self.content, ME)
        account(self.content, THEM)
        self.title = self.content / ME / GAME
        self.saves = self.title / '00000001'
        self.headers = self.title / 'Headers/00000001'
        self.local = write(self.saves / 'Auto/Save.dat', b'played')
        self.header = write(self.headers / 'Auto.header', package(1))
        self.foreign = [
            write(self.content / THEM / GAME / '00000001/Auto/Save.dat', b'theirs'),
            write(self.content / ME / OTHER / '00000001/Auto/Save.dat', b'other'),
            write(self.content / SHARED / GAME / '00000002/DLC/x', b'dlc'),
            write(self.title / 'Headers/00000002/dlc.header', b'dlc header'),
            write(self.title / '000B0000/Update', b'update')]
        self.rom = root / 'Rom'
        self.god = write(self.rom / GAME / '00007000/GAME', package())
        write(self.god.with_name('GAME.data') / 'Data0000', b'not bootable')
        self.settings = Settings()
        self.settings['Emulators', 'xenia_path'] = str(self.exe)
        self.ra = ra = sync_core.RetroArchInterface.__new__(sync_core.RetroArchInterface)
        ra.settings = self.settings
        ra.retroarch_executable = ''
        self.m = m = sync_core.AutoSyncManager.__new__(sync_core.AutoSyncManager)
        m.retroarch, m.settings = ra, self.settings
        m.log = Mock()
        self.meta = {'title_id': GAME}
        m.get_games = lambda: [{'rom_id': 7, 'is_downloaded': True, 'platform_slug': 'xbox-360',
                                'local_path': str(self.rom), 'romm_data': self.meta}]
        m.is_retroarch_running = lambda: False
        self.cloud = archive({'00000001/Auto/Save.dat': b'cloud'})
        for ctx in (patch.object(sync_core, 'IS_WINDOWS', True),
                    patch.object(sync_core, 'cache_dir', return_value=root / 'cache'),
                    patch.object(wx.profiles, 'profiles_in_use', return_value=False),
                    patch.object(win, '_documents', return_value=root / 'Documents'),
                    patch.object(win, 'pids', return_value=[])):
            ctx.start()
            self.addCleanup(ctx.stop)

    def play(self, rom=None):
        return self.ra.build_launch_command(str(rom or self.rom), 'Xbox 360', platform_slug='xbox360')

    def restore(self, data=None):
        return self.m._restore_folder_save({'rom_id': 7, '_data': data or self.cloud}, None, None)

    def assert_others(self):
        self.assertEqual([p.read_bytes() for p in self.foreign],
                         [b'theirs', b'other', b'dlc', b'dlc header', b'update'])

    def pack(self):
        row, = self.m._xbox360_units()
        self.assertEqual(row[:3], ('xbox360', 7, GAME))
        return row[3](self.root / 'packed.zip')

    def test_launch_and_storage_agree(self):
        unchanged = self.conf.read_bytes()
        cmd, error = self.play()
        self.assertIsNone(error)
        self.assertEqual(cmd, [str(self.exe), f'--config={self.conf}', f'--storage_root={self.storage}',
                               f'--content_root={self.content}', f'--logged_profile_slot_0_xuid={ME}',
                               '--fullscreen=true', str(self.god)])
        self.assertEqual(wx.snapshot(self.m, 7).saves, self.saves)
        self.assertEqual(self.conf.read_bytes(), unchanged)
        self.assertEqual(wx.content_dir(self.base), self.content)

    def test_installed_portable_and_explicit_data(self):
        exe = write(self.root / 'installed/xenia_canary.exe')
        documents = self.root / 'Documents/Xenia'
        self.assertEqual(win.data_dir('xenia', exe, self.settings), exe.parent)
        write(documents / xenia.CONFIG)
        self.assertEqual(wx.installation(exe, self.settings).content, documents / 'content')
        write(exe.parent / 'portable.txt')
        self.assertEqual(wx.installation(exe, self.settings).content, exe.parent / 'content')
        self.settings['Emulators', 'xenia_data_dir'] = str(self.base)
        self.assertEqual(wx.installation(exe, self.settings).content, self.content)
        self.assertFalse((exe.parent / 'content').exists())

    def test_unpacked_image_zar_arcade_and_non_game_files(self):
        folder = self.root / 'unpacked'
        write(folder / 'setup.xex')
        target = write(folder / 'game/default.xex')
        self.assertEqual(self.play(folder)[0][-1], str(target))
        for name in ('Disc 2.iso', 'Disc.zar', 'Game.XEX'):
            image = write(self.root / name, b'fixture')
            self.assertEqual(self.play(image)[0][-1], str(image.absolute()))
        arcade = write(self.root / 'Arcade', package(0xD0000))
        self.assertEqual(self.play(arcade)[0][-1], str(arcade))
        for bad in (write(self.root / 'update', package(0xB0000)),
                    write(self.root / 'DLC.iso', package(2)), write(self.root / 'readme.txt'),
                    self.root / 'missing.iso', self.god.with_name('GAME.data')):
            self.assertIsNone(self.play(bad)[0])

    def test_pinned_drive_missing_never_selects_another_build(self):
        self.settings['Emulators', 'xenia_path'] = str(self.root / 'USB/gone.exe')
        with patch.object(win, 'candidates', return_value=[str(self.exe)]) as candidates:
            self.assertIsNone(self.play()[0])
            self.assertFalse(self.restore())
            self.assertEqual(self.m._xbox360_units(), [])
            candidates.assert_not_called()

    def test_missing_or_bad_settings_do_not_create_directories(self):
        for bad in ('[Storage]\ncontent_root = "unfinished', '[Storage]\ncontent_root = 1',
                    '[Storage]\nstorage_root = "ambiguous"',
                    f"[Storage]\nstorage_root = '{self.root / 'absent'}'"):
            write(self.conf, bad)
            self.assertIsNone(self.play()[0])
            self.assertFalse(self.restore())
        self.assertFalse((self.root / 'absent').exists())

    def test_retrobat_profile_precedes_last_game_but_storage_must_match(self):
        bat = self.root / 'RetroBat'
        write(bat / 'retrobat.exe')
        exe = write(bat / 'emulators/xenia/xenia_canary.exe')
        self.settings['Emulators', 'xenia_path'] = str(exe)
        content = bat / 'saves/xbox360/xenia/content'
        account(content, ME)
        account(content, THEM)
        self.assertIsNone(self.play()[0])
        write(exe.parent / 'portable.txt')
        self.assertFalse(self.restore())
        write(exe.parent / xenia.CONFIG, f"[Storage]\ncontent_root = '{content.as_posix()}'\n"
              f"[Profiles]\nlogged_profile_slot_0_xuid = '{THEM}'")
        write(bat / 'emulationstation/.emulationstation/es_settings.cfg',
              f'<config><string name="xbox360.xenia_profile1" value="{THEM}"/>'
              f'<string name="xbox360[&quot;GAME&quot;].xenia_profile1" value="{ME}"/></config>')
        self.assertIn(f'--logged_profile_slot_0_xuid={ME}', self.play()[0])
        self.assertEqual(wx.snapshot(self.m, 7).saves, content / ME / GAME / xenia.SAVES)
        self.settings['Emulators', 'xenia_xuid'] = THEM
        self.assertIsNone(self.play()[0])

    def test_ambiguous_inactive_and_shared_profile(self):
        raw = self.conf.read_text(encoding='utf-8-sig').split('[Profiles]')[0]
        for value in ('', '0000000000000000', 'E123000000000000', '../'):
            write(self.conf, raw + f"[Profiles]\nlogged_profile_slot_0_xuid = '{value}'")
            self.assertFalse(self.restore())
            self.assertEqual(self.m._xbox360_units(), [])
        self.settings['Emulators', 'xenia_xuid'] = ME
        self.assertEqual(wx.snapshot(self.m, 7).install.profile, ME)
        self.assert_others()

    def test_first_profile_is_pinned_but_shared_ludo_needs_explicit_mapping(self):
        self.conf.unlink()
        self.assertIsNotNone(self.play()[0])
        self.assertFalse(self.restore())
        account(self.base / 'content', ME)
        self.assertIn(f'--logged_profile_slot_0_xuid={ME}', self.play()[0])
        with patch.object(wx.profiles, 'profiles_in_use', return_value=True):
            self.assertIsNone(self.play()[0])
            self.settings['Emulators', 'xenia_xuid'] = ME
            self.assertIn(f'--logged_profile_slot_0_xuid={ME}', self.play()[0])

    def test_mismatched_game_id_and_update_do_not_sync(self):
        self.meta['save_target'] = OTHER
        self.assertFalse(self.restore())
        self.assertEqual(self.m._xbox360_units(), [])
        self.meta.clear()
        write(self.god, package(2))
        self.assertFalse(self.restore())
        self.assert_others()

    def test_roundtrip_preserves_headers_and_backs_up_both_trees(self):
        original = self.pack().read_bytes()
        self.assertEqual(self.pack().read_bytes(), original)
        with zipfile.ZipFile(io.BytesIO(original)) as z:
            self.assertEqual([i.filename for i in z.infolist() if not i.is_dir()],
                             ['00000001/Auto/Save.dat'])
            self.assertTrue(z.comment.startswith(xenia._COMMENT))
        write(self.local, b'new progress')
        write(self.header, xenia.make_header('Auto', GAME, 'New'))
        self.assertTrue(self.restore(original), self.m.log.call_args)
        self.assertEqual(self.local.read_bytes(), b'played')
        self.assertEqual(self.header.read_bytes(), xenia.make_header('Auto', GAME, 'Chapter 4'))
        backup, = (self.root / 'cache/save_backups/xbox360' / ME).iterdir()
        self.assertEqual((backup / '00000001/Auto/Save.dat').read_bytes(), b'new progress')
        self.assertEqual((backup / 'Headers/00000001/Auto.header').read_bytes(),
                         xenia.make_header('Auto', GAME, 'New'))
        self.assert_others()

    def test_headerless_and_explicit_profile_layouts(self):
        original = self.header.read_bytes()
        self.assertTrue(self.restore())
        self.assertEqual(self.header.read_bytes(), original)
        self.assertTrue(self.restore(archive({f'{GAME}/00000001/Slot 2/progress': b'next'})))
        self.assertFalse(self.local.exists())
        self.assertEqual((self.headers / 'Slot 2.header').read_bytes(), xenia.make_header('Slot 2', GAME))
        data = archive({f'content/{ME}/{GAME}/00000001/Auto/Save.dat': b'full',
                        f'content/{ME}/{GAME}/Headers/00000001/Auto.header': package(1),
                        f'content/{SHARED}/{GAME}/00000002/DLC/x': b'ignored'})
        self.assertTrue(self.restore(data))
        self.assertEqual(self.local.read_bytes(), b'full')
        self.assert_others()

    def test_bad_header_pair_or_comment_never_changes_live_files(self):
        for raw in (b'broken', package(1, OTHER), package(2),
                    xenia.make_header('Auto', OTHER), xenia.make_header('Slot 2', GAME)):
            bad = archive({'00000001/Auto/y': b'new', 'Headers/00000001/Auto.header': raw})
            self.assertFalse(self.restore(bad))
        self.assertFalse(self.restore(archive({'00000001/Auto/y': b'new'}, xenia._COMMENT + b'bad')))
        self.assertEqual(self.local.read_bytes(), b'played')
        self.assertEqual(self.header.read_bytes(), package(1))

    def test_foreign_or_unsafe_archive_never_changes_local_save(self):
        for path in (f'{OTHER}/00000001/A/y', f'{THEM}/{GAME}/00000001/A/y',
                     f'{SHARED}/{GAME}/00000001/A/y', '00000001/../Auto/y', '00000001/C:/path',
                     '00000001/Auto/y:stream', '00000001/CON/y', '00000001/Auto./x'):
            self.assertFalse(self.restore(archive({path: b'new'})), path)
        self.assertFalse(self.restore(archive({'00000001/A/y': b'a', '00000001/a/Y': b'b'})))
        self.assertEqual(self.local.read_bytes(), b'played')
        self.assert_others()

    def test_start_after_download_and_local_or_profile_change_defer(self):
        def during(action):
            def download(op, staged, *args):
                staged.write_bytes(op['_data'])
                action()
                return True
            with patch.object(self.m, '_stage_save', download):
                self.assertFalse(self.restore())
        with patch.object(win, 'pids', return_value=[7]), patch.object(self.m, '_stage_save') as stage:
            self.assertFalse(self.restore())
            stage.assert_not_called()
        with patch.object(win, 'pids', return_value=[]) as pids:
            during(lambda: setattr(pids, 'return_value', [42]))
        during(lambda: write(self.local, b'newest'))
        during(lambda: write(self.header, package(1, GAME, 'New progress')))
        during(lambda: self.settings.update({('Emulators', 'xenia_xuid'): THEM}))
        self.assertEqual(self.local.read_bytes(), b'newest')
        self.assert_others()

    def test_romm_confirm_only_after_publishing_both_trees(self):
        client = self.m.romm_client = Mock()
        op = {'rom_id': 7, 'save_id': 5, 'file_name': 'autosave.zip'}

        def download(sid, kind, dest, **kwargs):
            self.assertIsNone(kwargs['device_id'])
            self.assertEqual(kwargs['session_id'], 'session')
            self.assertNotEqual(dest.name, 'autosave.zip')
            dest.write_bytes(self.cloud)
            return True

        def confirm(*args, **kwargs):
            self.assertEqual(self.local.read_bytes(), b'cloud')
            self.assertTrue(self.header.is_file())
            self.assertTrue(kwargs['content_hash'])

        client.download_save_by_id.side_effect = download
        client.confirm_save_downloaded.side_effect = confirm
        with patch.object(wx, '_publish', side_effect=PermissionError('locked')):
            self.assertFalse(self.m._restore_folder_save(op, 'dev', 'session'))
        client.confirm_save_downloaded.assert_not_called()
        self.assertEqual(self.local.read_bytes(), b'played')
        self.assertTrue(self.m._restore_folder_save(op, 'dev', 'session'))
        client.confirm_save_downloaded.assert_called_once()
        self.assertEqual(list((self.root / 'cache/incoming_saves').iterdir()), [])

    def test_changed_disk_invalidates_pending_upload(self):
        row, = self.m._xbox360_units()
        write(self.conf, '')
        account(self.base / 'content', ME)
        self.assertIsNone(row[3](self.root / 'pending.zip'))
        self.assertFalse((self.root / 'pending.zip').exists())

    def test_second_rename_failure_rolls_back_both_trees(self):
        rename = Path.rename

        def locked(src, dest):
            if src.name == 'headers' and dest == self.headers:
                raise PermissionError('header folder is locked')
            return rename(src, dest)

        with patch.object(Path, 'rename', locked):
            self.assertFalse(self.restore())
        self.assertEqual(self.local.read_bytes(), b'played')
        self.assertEqual(self.header.read_bytes(), package(1))
        self.assert_others()

    def test_shared_file_is_not_overwritten(self):
        try:
            os.link(self.local, self.root / 'hardlink')
        except OSError:
            self.skipTest('no hard links on this volume')
        self.assertFalse(self.restore())
        self.assertEqual(self.local.read_bytes(), b'played')

    def test_running_renamed_exe(self):
        proc = Mock(info={'pid': 42, 'exe': str(self.exe), 'name': 'custom.exe'})
        with patch('psutil.process_iter', return_value=[proc]):
            self.assertEqual(real_pids('xenia', self.settings), [42])
            proc.info['exe'] = None
            self.assertEqual(real_pids('xenia', self.settings), [42])


if __name__ == '__main__':
    unittest.main()
