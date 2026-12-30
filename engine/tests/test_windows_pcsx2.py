"""Windows PS2 launch and sync. Only temporary installs, cards and fake discs."""
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import (pcsx2_standalone as pcsx2, ps2_memcard,  # noqa: E402
                              sync_core, windows_emulators as windows)


def write(path, data=b''):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def save_zip(payload=b'progress'):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as z:
        z.writestr('BASCUS-97490LV5RG_00/icon.sys', payload)
    return stream.getvalue()


class Settings:
    def __init__(self, exe):
        self.config = {'Emulators': {'pcsx2_path': str(exe)},
                       'CoreOverrides': {'ps2': 'standalone:pcsx2'}}

    def get(self, section, key, default=''):
        return self.config.get(section, {}).get(key, default)


class WindowsPCSX2(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = self.root = Path(temp.name)
        self.exe = write(root / 'Taşınabilir 東京/pcsx2-qt.exe', b'MZ -gamecfg')
        self.settings = Settings(self.exe)
        write(self.exe.parent / 'portable.txt', b'profile\n')
        self.data = self.exe.parent / 'profile'
        self.ini = write(self.data / 'inis/PCSX2.ini',
                         b'[Folders]\r\nMemoryCards = Cards\r\nBios = Firmware\r\n'
                         b'GameSettings = Games\r\nSavestates = State\r\n'
                         b'[MemoryCards]\r\nSlot1_Filename = Family.ps2\r\n')
        self.shared = write(self.data / 'Cards/Family.ps2', b'family')
        self.bios = write(self.data / 'Firmware/PS2.bin',
                          b'PS20230AC20080220'.ljust(pcsx2.BIOS_SIZE, b'\0'))
        self.disc = write(root / 'roms/ps2/Disc 1.bin', b'disc')
        write(self.disc.with_suffix('.cue'), b'FILE "Disc 1.bin" BINARY')
        write(self.disc.parent / 'Disc 2.iso', b'disc2')
        self.rom = write(self.disc.parent / 'Game.m3u',
                          b'\xef\xbb\xbfDisc 1.cue\r\nDisc 2.iso\r\n')
        self.saves = root / 'Saves'
        self.card = self.saves / 'ps2/Game.ps2'
        self.opt = root / 'RA/Options'
        self.cfg = write(root / 'RA/retroarch.cfg',
                         b'rgui_config_directory = ":/Options"\nsort_savefiles_by_content_enable = "true"\n')
        self.ra = ra = sync_core.RetroArchInterface.__new__(sync_core.RetroArchInterface)
        ra.settings = self.settings
        ra.save_dirs = {'saves': self.saves}
        ra.retroarch_executable = str(write(root / 'RA/retroarch.exe'))
        ra.cores_dir = root / 'RA/cores'
        self.dll = write(ra.cores_dir / 'pcsx2_libretro.dll')
        ra.bios_manager = Mock(system_dir=str(root / 'System'))
        for ctx in (patch.dict(os.environ, HOME=temp.name, USERPROFILE=temp.name),
                    patch.object(sync_core, 'IS_WINDOWS', True),
                    patch.object(sync_core, 'library_dir', return_value=root / 'Library'),
                    patch.object(sync_core, 'cache_dir', return_value=root / 'Cache'),
                    patch.object(sync_core.title_ids, 'title_id_from_rom', return_value='SCUS-97490'),
                    patch.object(windows, '_documents', return_value=root / 'Documents'),
                    patch.object(windows, 'pids', return_value=[])):
            ctx.start()
            self.addCleanup(ctx.stop)

    def play(self):
        return self.ra.build_launch_command(str(self.rom), 'PlayStation 2', platform_slug='ps2')

    def test_portable_gamecfg_boots_cue_but_shares_playlist_card(self):
        original = self.ini.read_bytes()
        own = write(self.data / 'Games/SCUS-97490_CD123456.ini',
                    b'[Patches]\nEnable = a\nEnable = b\n[MemoryCards]\nSlot2_Enable = true\n')
        cmd, error = self.play()
        self.assertIsNone(error)
        self.assertEqual(cmd[0], str(self.exe))
        self.assertEqual(cmd[-2:], ['--', str(self.disc)])
        cfg = Path(cmd[cmd.index('-gamecfg') + 1]).read_text(encoding='utf-8')
        self.assertIn('Enable = a\nEnable = b', cfg)
        self.assertIn('Slot2_Enable = false', cfg)
        self.assertNotIn('Slot2_Enable = true', cfg)
        slot = next(v for s, k, v, _ in pcsx2._ini_lines(cfg) if k == 'slot1_filename')
        self.assertTrue((self.data / 'Cards' / slot).samefile(self.card))
        self.assertIn(b'Slot2_Enable = true', own.read_bytes())
        self.assertEqual(self.ini.read_bytes(), original)
        self.assertEqual(self.shared.read_bytes(), b'family')
        self.assertEqual(self.ra._pcee2_card_home(self.rom, 'pcsx2'), self.card)

    def test_old_build_does_not_start_or_touch_cards(self):
        self.exe.write_bytes(b'MZ older')
        cmd, error = self.play()
        self.assertIsNone(cmd)
        self.assertIn('-gamecfg', error)
        self.assertFalse(self.card.exists())

    def test_mounted_card_and_missing_bios_block_launch(self):
        self.bios.unlink()
        cmd, error = self.play()
        self.assertIsNone(cmd)
        self.assertIn('BIOS', error)
        self.assertFalse(self.card.exists())
        self.assertEqual(self.shared.read_bytes(), b'family')

    def test_offline_pin_does_not_select_another_copy(self):
        self.exe.unlink()
        with patch.object(windows, 'candidates', return_value=iter(['other.exe'])):
            self.assertEqual(windows.executable('pcsx2', pcsx2.SPEC, self.settings), '')

    def test_custom_folder_without_datapath_is_not_assumed(self):
        folder = self.root / 'Other/PCSX2'
        folder.mkdir(parents=True)
        self.settings.config['Emulators']['pcsx2_data_dir'] = str(folder)
        cmd, error = self.play()
        self.assertIsNone(cmd)
        self.assertIn('portable', error.lower())
        self.assertFalse(self.card.exists())

    def test_utf16_support_and_read_only_discovery(self):
        self.exe.write_bytes(b'MZ' + '-gamecfg'.encode('utf-16le'))
        self.assertTrue(pcsx2.supports_gamecfg(self.exe))
        self.assertNotIn('armsx2', pcsx2.specs('AMD64'))
        self.assertIn('armsx2', pcsx2.specs('ARM64'))
        with patch.object(windows, 'candidates', return_value=iter(())):
            row = next(r for r in windows.status(self.settings) if r['key'] == 'pcsx2')
        self.assertTrue(row['gamecfg'])
        self.assertEqual(row['settings_file'], str(self.ini))
        self.assertEqual(row['bios_directory'], str(self.bios.parent))
        self.assertEqual(row['memory_card_directory'], str(self.shared.parent))
        self.assertEqual(row['state_directory'], str(self.data / 'State'))
        self.assertFalse(self.saves.exists())
        self.assertFalse((self.data / 'State').exists())

    def test_portable_ini_and_custom_installed_data_root(self):
        from romm_sync_engine import windows_pcsx2 as win
        (self.exe.parent / 'portable.txt').unlink()
        flag = write(self.exe.parent / 'portable.ini')
        self.assertEqual(win.data_root(self.exe, 'pcsx2', self.settings), (self.exe.parent, []))
        flag.unlink()
        self.assertEqual(win.data_root(self.exe, 'pcsx2', self.settings)[0],
                         self.root / 'Documents/PCSX2')
        self.exe.write_bytes(b'MZ -gamecfg -datapath')
        chosen = self.root / 'My Data/PCSX2'
        chosen.mkdir(parents=True)
        self.settings.config['Emulators']['pcsx2_data_dir'] = str(chosen)
        self.assertEqual(win.data_root(self.exe, 'pcsx2', self.settings),
                         (chosen, ['-datapath', str(chosen.parent)]))

    def test_region_bios_provisioning_leaves_other_files_alone(self):
        self.bios.unlink()
        mine = write(self.bios.parent / 'other.txt', b'mine')
        for region in ('E', 'A'):
            write(self.root / ('System/pcsx2/bios/' + region + '.bin'),
                  f'PS20230{region}C20080220'.encode().ljust(pcsx2.BIOS_SIZE, b'\0'))
        self.assertIsNone(self.play()[1])
        self.assertTrue((self.bios.parent / 'A.bin').is_file())
        self.assertFalse((self.bios.parent / 'E.bin').exists())
        self.assertEqual(mine.read_bytes(), b'mine')

    def test_lrps2_and_standalone_share_progress_in_both_directions(self):
        self.assertIsNone(self.play()[1])
        ps2_memcard.restore_zip(str(self.card), save_zip(b'first'), 'SCUS-97490')
        self.settings.config['CoreOverrides']['ps2'] = 'pcsx2'
        self.ra._launch_overlay_config = Mock(return_value=str(self.cfg))
        cmd, error = self.ra.build_launch_command(
            str(self.rom), 'PlayStation 2', core_name='pcsx2', platform_slug='ps2')
        self.assertIsNone(error)
        self.assertIn(str(self.dll), cmd)
        self.assertIn(str(self.rom), cmd)
        for name in ('LRPS2', 'ParaLLEl PS2'):
            opt = self.opt / name / 'Game.opt'
            self.assertIn('pcsx2_shared_memory_cards = "disabled"', opt.read_text())
        core_card = self.ra._pcee2_card_home(self.rom, 'pcsx2')
        self.assertEqual(ps2_memcard.save_contents(core_card.read_bytes()),
                         ps2_memcard.save_contents(save_zip(b'first')))
        ps2_memcard.restore_zip(str(core_card), save_zip(b'second'), 'SCUS-97490')
        self.settings.config['CoreOverrides']['ps2'] = 'standalone:pcsx2'
        cmd, error = self.play()
        self.assertIsNone(error)
        cfg = Path(cmd[cmd.index('-gamecfg') + 1]).read_text(encoding='utf-8')
        slot = next(v for s, k, v, _ in pcsx2._ini_lines(cfg) if k == 'slot1_filename')
        card = self.shared.parent / slot
        self.assertEqual(ps2_memcard.save_contents(card.read_bytes()),
                         ps2_memcard.save_contents(save_zip(b'second')))

    def test_core_sorted_card_is_used_directly_and_sorting_is_restored(self):
        original = 'sort_savefiles_enable = "true"\nsort_savefiles_by_content_enable = "true"\n'
        self.cfg.write_text(original, encoding='utf-8')
        ra = self.ra
        ra.save_dirs['states'] = self.root / 'My States'
        ra.save_state_on_quit = None
        ra._core_dir_override = ra._info_dir_override = lambda *args: ''
        ra._menu_toggle_combo = lambda: None
        ra._profile_save_dirs = lambda: None
        card = self.saves / 'PCEE2/Game.ps2'
        card.parent.mkdir(parents=True)
        ps2_memcard.restore_zip(str(card), save_zip(), 'SCUS-97490')
        self.settings.config['CoreOverrides']['ps2'] = 'pcsx2'
        cmd, error = ra.build_launch_command(
            str(self.rom), 'PlayStation 2', core_name='pcsx2', platform_slug='ps2')
        self.assertIsNone(error)
        overlay = Path(cmd[cmd.index('--appendconfig') + 1]).read_text(encoding='utf-8')
        self.assertIn(f'savefile_directory = "{card.parent}"', overlay)
        self.assertIn(f'savestate_directory = "{ra.save_dirs["states"]}"', overlay)
        self.assertIn('sort_savefiles_enable = "false"', overlay)
        self.assertIn('sort_savefiles_by_content_enable = "false"', overlay)
        self.assertEqual(self.cfg.read_text(), original)
        # Emulate RetroArch saving appended values on exit.
        self.cfg.write_text(original.replace('true', 'false'), encoding='utf-8')
        ra.restore_overlaid_settings()
        self.assertEqual(self.cfg.read_text(), original)
        self.assertFalse((self.saves / 'LRPS2/Game.ps2').exists())

    def test_another_emulator_holding_the_card_prevents_a_second_launch(self):
        windows.pids.side_effect = lambda key, settings: [42] if key == 'retroarch' else []
        cmd, error = self.play()
        self.assertIsNone(cmd)
        self.assertIn('running', error)
        self.assertFalse(self.card.exists())

    def test_no_shared_card_or_alias(self):
        self.rom = write(self.rom.parent / 'Mcd001.iso')
        self.assertIsNone(self.play()[0])
        self.rom = write(self.rom.parent / 'Family.iso')
        self.ra.save_dirs['saves'] = self.shared.parent
        self.ra.get_save_subdir_mode = lambda kind: 'flat'
        self.assertIsNone(self.play()[0])
        self.assertEqual(self.shared.read_bytes(), b'family')

    def test_no_launch_when_game_options_are_disabled(self):
        self.cfg.write_bytes(b'game_specific_options = "false"\n')
        self.settings.config['CoreOverrides']['ps2'] = 'pcsx2'
        self.ra._launch_overlay_config = Mock(return_value=str(self.cfg))
        cmd, error = self.ra.build_launch_command(
            str(self.rom), 'PlayStation 2', core_name='pcsx2', platform_slug='ps2')
        self.assertIsNone(cmd)
        self.assertIn('game-specific', error)

    @unittest.skipUnless(os.name == 'nt', 'native Windows junction')
    def test_windows_junction_survives_atomic_card_replacement(self):
        from romm_sync_engine import windows_pcsx2 as win
        write(self.card, b'old')
        slot = win.junction_slot(self.card, self.shared.parent)
        self.assertTrue((self.shared.parent / slot).samefile(self.card))
        write(self.card.with_suffix('.new'), b'new').replace(self.card)
        self.assertEqual((self.shared.parent / slot).read_bytes(), b'new')
        self.assertEqual(win.junction_slot(self.card, self.shared.parent), slot)

    def manager(self, server):
        m = sync_core.AutoSyncManager.__new__(sync_core.AutoSyncManager)
        m.log = Mock()
        m.retroarch = self.ra
        m.settings = self.settings
        m.is_retroarch_running = lambda: False
        m._launch_stems = {}
        m._record_synced = Mock()
        self.ra.get_save_files = lambda: {'saves': []}
        m.get_games = lambda: [{'rom_id': 7, 'local_path': str(self.rom), 'platform_slug': 'ps2'}]
        m.romm_client = Mock()

        def download(save_id, kind, target, **kwargs):
            self.assertIsNone(kwargs['device_id'])
            write(target, server)
            return True

        m.romm_client.download_save_by_id.side_effect = download
        return m

    def test_busy_before_and_during_download_never_confirms(self):
        op = {'rom_id': 7, 'save_id': 8, 'file_name': 'a.zip'}
        m = self.manager(save_zip())
        windows.pids.return_value = [444]
        self.assertFalse(m._restore_ps2_save(op, 'device', None))
        m.romm_client.download_save_by_id.assert_not_called()
        windows.pids.return_value = []
        original = m.romm_client.download_save_by_id.side_effect

        def start_emulator(*args, **kwargs):
            windows.pids.return_value = [555]
            return original(*args, **kwargs)

        m.romm_client.download_save_by_id.side_effect = start_emulator
        self.assertFalse(m._restore_ps2_save(op, 'device', None))
        m.romm_client.confirm_save_downloaded.assert_not_called()
        self.assertFalse(self.card.exists())

    def test_change_after_download_check_does_not_replace_new_progress(self):
        from romm_sync_engine import windows_pcsx2 as win
        self.card.parent.mkdir(parents=True)
        ps2_memcard.restore_zip(str(self.card), save_zip(), 'SCUS-97490')
        m = self.manager(save_zip(b'remote'))
        op = {'rom_id': 7, 'save_id': 8, 'file_name': 'Game.zip'}
        replace = win.replace_card

        def save_just_before_staging(*args, **kwargs):
            ps2_memcard.restore_zip(str(self.card), save_zip(b'new local'), 'SCUS-97490')
            return replace(*args, **kwargs)

        with patch.object(win, 'replace_card', save_just_before_staging):
            self.assertFalse(m._restore_ps2_save(op, 'device', None))
        self.assertEqual(ps2_memcard.save_contents(self.card.read_bytes()),
                         ps2_memcard.save_contents(save_zip(b'new local')))
        m.romm_client.confirm_save_downloaded.assert_not_called()
        m._record_synced.assert_not_called()

    def test_locked_card_preserves_previous_backup(self):
        self.card.parent.mkdir(parents=True)
        ps2_memcard.restore_zip(str(self.card), save_zip(), 'SCUS-97490')
        old = self.card.read_bytes()
        backup = write(Path(str(self.card) + '.backup'), b'previous backup')
        m = self.manager(save_zip(b'remote'))
        op = {'rom_id': 7, 'save_id': 8, 'file_name': 'Game.zip'}
        replace = os.replace

        def locked(src, dest):
            if Path(dest) == self.card:
                raise PermissionError('locked')
            return replace(src, dest)

        with patch.object(os, 'replace', locked):
            self.assertFalse(m._restore_ps2_save(op, 'device', None))
        self.assertEqual(self.card.read_bytes(), old)
        self.assertEqual(backup.read_bytes(), b'previous backup')
        m.romm_client.confirm_save_downloaded.assert_not_called()
        m._record_synced.assert_not_called()

    def test_rapid_card_restore_preserves_both_backups(self):
        self.card.parent.mkdir(parents=True)
        ps2_memcard.restore_zip(str(self.card), save_zip(), 'SCUS-97490')
        old = self.card.read_bytes()
        backup = write(Path(str(self.card) + '.backup'), b'previous backup')
        m = self.manager(save_zip(b'remote'))
        op = {'rom_id': 7, 'save_id': 8, 'file_name': 'Game.zip'}
        with patch('romm_sync_engine.windows_pcsx2.time.time', return_value=backup.stat().st_mtime):
            self.assertTrue(m._restore_ps2_save(op, 'device', None))
        self.assertEqual(backup.read_bytes(), old)
        previous, = self.card.parent.glob(self.card.name + '.local-*')
        self.assertEqual(previous.read_bytes(), b'previous backup')

    def test_locked_backup_keeps_both_previous_copies(self):
        self.card.parent.mkdir(parents=True)
        ps2_memcard.restore_zip(str(self.card), save_zip(), 'SCUS-97490')
        old = self.card.read_bytes()
        backup = write(Path(str(self.card) + '.backup'), b'previous backup')
        m = self.manager(save_zip(b'remote'))
        op = {'rom_id': 7, 'save_id': 8, 'file_name': 'Game.zip'}
        replace = os.replace

        def locked(src, dest):
            if Path(dest) == backup:
                raise PermissionError('locked')
            return replace(src, dest)

        with patch.object(os, 'replace', locked):
            self.assertTrue(m._restore_ps2_save(op, 'device', None))
        self.assertEqual(backup.read_bytes(), b'previous backup')
        recovery, = self.card.parent.glob('.ludo-*.backup')
        self.assertEqual(recovery.read_bytes(), old)
        self.assertIn(str(recovery), m.log.call_args.args[0])
        self.assertEqual(ps2_memcard.save_contents(self.card.read_bytes()),
                         ps2_memcard.save_contents(save_zip(b'remote')))
        m.romm_client.confirm_save_downloaded.assert_called_once()

    def check_separate_saves(self, other):
        from romm_sync_engine import windows_pcsx2 as win
        self.saves = other / 'Saves 東京'
        self.card = self.saves / 'ps2/Game.ps2'
        self.ra.save_dirs['saves'] = self.saves
        states = self.saves / 'States'
        sentinel = write(states / 'Game.00.p2s', b'preserve')
        self.ini.write_text(self.ini.read_text().replace('Savestates = State',
                            f'Savestates = {states}'), encoding='utf-8')
        original = self.ini.read_bytes()
        _, folders, _, _ = win.configuration(self.exe, 'pcsx2', self.settings)
        self.assertEqual(folders['Savestates'], states)
        cmd, error = self.play()
        self.assertIsNone(error)
        cfg = Path(cmd[cmd.index('-gamecfg') + 1]).read_text(encoding='utf-8')
        slot = next(v for _, k, v, _ in pcsx2._ini_lines(cfg) if k == 'slot1_filename')
        self.assertFalse(Path(slot).is_absolute())
        mounted = folders['MemoryCards'] / slot
        self.assertTrue(mounted.samefile(self.card))
        if self.card.drive != self.root.drive:
            self.assertTrue(mounted.parent.name.startswith('.ludo-'))
        m = self.manager(save_zip(b'remote'))
        op = {'rom_id': 7, 'save_id': 8, 'file_name': 'Game.zip'}
        self.assertTrue(m._restore_ps2_save(op, 'device', None))
        m.romm_client.confirm_save_downloaded.assert_called_once()
        self.assertTrue(mounted.samefile(self.card))
        self.assertEqual(ps2_memcard.save_contents(mounted.read_bytes()),
                         ps2_memcard.save_contents(save_zip(b'remote')))
        self.assertEqual(self.ra._pcee2_card_home(self.rom, 'pcsx2'), self.card)
        self.assertEqual(self.ini.read_bytes(), original)
        self.assertEqual(sentinel.read_bytes(), b'preserve')
        self.assertEqual(self.shared.read_bytes(), b'family')

    def test_nested_states_and_separate_portable_saves(self):
        self.check_separate_saves(self.root / 'Other Folder')

    @unittest.skipUnless(os.name == 'nt', 'Windows volumes')
    def test_card_restore_across_windows_volumes(self):
        # Explicit test root only. Never probe drives or write to a drive root.
        second = os.environ.get('LUDO_PS2_TEST_SECOND_TEMP')
        if not second:
            self.skipTest('No second Windows temp volume available')
        with tempfile.TemporaryDirectory(dir=second) as tmp:
            other = Path(tmp).resolve()
            self.assertNotEqual(self.root.resolve().drive.lower(), other.drive.lower())
            self.assertNotEqual(self.root.stat().st_dev, other.stat().st_dev)
            self.check_separate_saves(other)
            self.retrobat()
            target = other / 'RetroBat Saves'
            target.mkdir()
            self.launcher.write_text(f'saves={target}\n', encoding='utf-8')
            self.assertIsNone(self.play()[1])
            self.assertTrue((target / 'ps2/Game.ps2').is_file())
            self.assertFalse(self.wrong.exists())
            print(f'PS2 card restore verified across volumes {self.root.drive} and {other.drive}')

    def retrobat(self):
        base = self.root.resolve() / 'RetroBat'
        write(base / 'retrobat.exe')
        self.home = base / 'emulationstation/.emulationstation'
        self.launcher = write(self.home.parent / 'emulatorLauncher.cfg',
                              b'\xef\xbb\xbf# Portable\nhome=.\\.emulationstation\n'
                              b'saves=.\\..\\saves\nbios=.\\..\\bios\n')
        self.templates = write(self.home / 'es_savestates.cfg',
                               b'<savestates><emulator name="libretro">'
                               b'<directory>{{system}}/libretro.{{core}}</directory>'
                               b'</emulator></savestates>')
        (base / 'bios').mkdir()
        self.ps2 = base / 'saves/ps2'
        self.ps2.mkdir(parents=True)
        self.card = self.ps2 / 'Game.ps2'
        self.wrong = base / 'saves/gba'
        ra = self.ra
        self.cfg = write(base / 'emulators/retroarch/retroarch.cfg',
                         (f'savefile_directory = "{self.wrong}"\n'
                          f'savestate_directory = "{self.wrong / "libretro.mgba"}"\n'
                          'sort_savefiles_by_content_enable = "true"\n'
                          'sort_savestates_enable = "true"\n'
                          'game_specific_options = "false"\n').encode())
        ra.retroarch_executable = str(write(self.cfg.parent / 'retroarch.exe'))
        ra.cores_dir = self.cfg.parent / 'cores'
        self.dll = write(ra.cores_dir / 'pcsx2_libretro.dll')
        ra.save_dirs = {'saves': self.wrong, 'states': self.wrong / 'libretro.mgba'}
        ra.save_state_on_quit = None
        ra._core_dir_override = ra._info_dir_override = lambda *args: ''
        ra._menu_toggle_combo = lambda: None
        ra._profile_save_dirs = lambda: None
        return base

    def test_retrobat_last_system_cannot_receive_ps2_progress(self):
        self.retrobat()
        cfg = self.cfg.read_bytes()
        cmd, err = self.play()
        self.assertIsNone(err)
        gamecfg = Path(cmd[cmd.index('-gamecfg') + 1]).read_text(encoding='utf-8')
        slot = next(v for s, k, v, _ in pcsx2._ini_lines(gamecfg) if k == 'slot1_filename')
        self.assertTrue((self.shared.parent / slot).samefile(self.card))
        self.assertEqual(self.cfg.read_bytes(), cfg)
        self.assertFalse(self.wrong.exists())

        self.cfg.write_bytes(cfg.replace(b'gba', b'snes'))
        old = write(self.wrong / self.card.name, b'foreign')
        shared = write(self.ps2 / 'pcsx2/memcards/Mcd001.ps2', b'family')
        write(self.ps2 / 'Mcd002.ps2', b'another')
        state = write(self.ps2 / 'libretro.pcsx2/Game.state1')
        scan = self.ra.get_save_files
        found = scan()
        self.assertEqual([Path(f['path']) for f in found['saves']], [self.card])
        self.assertEqual([Path(f['path']) for f in found['states']], [state])
        m = self.manager(save_zip())
        op = {'rom_id': 7, 'save_id': 8, 'file_name': 'Game.zip'}
        self.assertEqual(m._ps2_card_path(op, self.wrong, [{'path': str(old)}]), self.card)
        self.assertTrue(m._restore_ps2_save(op, 'device', None))
        self.assertEqual(ps2_memcard.save_contents(self.card.read_bytes()),
                         ps2_memcard.save_contents(save_zip()))
        self.assertEqual(old.read_bytes(), b'foreign')
        self.assertEqual(shared.read_bytes(), b'family')
        self.assertEqual(self.cfg.read_bytes(), cfg.replace(b'gba', b'snes'))

    def test_retrobat_per_game_bios_and_core_state_template_are_session_only(self):
        base = self.retrobat()
        custom = self.root.resolve() / 'Custom Saves'
        custom.mkdir()
        self.launcher.write_text(f'; comment\nSAVES = "{custom}"\n', encoding='utf-8')
        self.settings.config['Download'] = {'save_directory': str(self.wrong)}
        self.templates.write_text('<savestates><emulator name="libretro" '
                                  'directory="{{system}}/States/{{emulator}}.{{core}}"/>'
                                  '</savestates>', encoding='utf-8')
        bios = base / 'Special BIOS'
        bios.mkdir()
        settings = write(self.home / 'es_settings.cfg',
                         (f'<config><string name="global.bios_overrides" value="{base}"/>'
                          f'<string name="ps2.bios_overrides" value="{base / "bios"}"/>'
                          f'<string name="ps2[&quot;Game.m3u&quot;].bios_overrides" value="{bios}"/>'
                          '</config>').encode())
        before = {p: p.read_bytes() for p in (self.cfg, settings, self.templates, self.launcher)}
        self.settings.config['CoreOverrides']['ps2'] = 'pcsx2'
        cmd, err = self.ra.build_launch_command(
            str(self.rom), 'PlayStation 2', core_name='pcsx2', platform_slug='ps2')
        self.assertIsNone(err)
        overlay = Path(cmd[cmd.index('--appendconfig') + 1]).read_text(encoding='utf-8')
        folder = custom / 'ps2'
        states = folder / 'States/libretro.pcsx2'
        self.assertIn(f'savefile_directory = "{folder}"', overlay)
        self.assertIn(f'savestate_directory = "{states}"', overlay)
        self.assertIn(f'system_directory = "{bios}"', overlay)
        self.assertIn('sort_savestates_enable = "false"', overlay)
        self.assertIn('game_specific_options = "true"', overlay)
        opt = sync_core.cache_dir() / 'retrobat/LRPS2/Game.opt'
        self.assertIn('pcsx2_shared_memory_cards = "disabled"', opt.read_text())
        self.assertIn(f'rgui_config_directory = "{opt.parent.parent}"', overlay)
        self.assertEqual({p: p.read_bytes() for p in before}, before)
        self.assertFalse(self.wrong.exists())
        m = self.manager(save_zip())
        game = m.get_games()[0]
        m._state_stems_for_game = lambda game: ['Game']
        self.assertEqual(m.state_location_for_game(game), (states, states, 'Game'))
        self.assertEqual(m._download_dir('states', game, 'mgba'), states)
        self.assertEqual(m._download_dir('saves', game, 'mgba'), folder)
        self.cfg.write_text('game_specific_options = "true"\n'
                            'sort_savestates_enable = "false"\n', encoding='utf-8')
        self.ra.restore_overlaid_settings()
        self.assertIn('game_specific_options = "false"', self.cfg.read_text())
        self.assertIn('sort_savestates_enable = "true"', self.cfg.read_text())

    def test_retrobat_changed_root_during_download_never_confirms(self):
        self.retrobat()
        m = self.manager(save_zip())
        download = m.romm_client.download_save_by_id.side_effect
        other = self.root / 'Other'
        other.mkdir()

        def move(*args, **kwargs):
            self.launcher.write_text(f'saves={other}\n', encoding='utf-8')
            return download(*args, **kwargs)

        m.romm_client.download_save_by_id.side_effect = move
        op = {'rom_id': 7, 'save_id': 8, 'file_name': 'Game.zip'}
        self.assertFalse(m._restore_ps2_save(op, 'device', None))
        m.romm_client.confirm_save_downloaded.assert_not_called()
        self.assertFalse(self.card.exists())
        self.assertFalse((other / 'ps2').exists())

    def test_retrobat_offline_configuration_never_uses_last_console(self):
        self.retrobat()
        self.launcher.write_bytes(b'saves=..\\Offline\\Saves\n')
        self.assertIn('RetroBat', self.play()[1])
        m = self.manager(save_zip())
        op = {'rom_id': 7, 'save_id': 8, 'file_name': 'Game.zip'}
        self.assertFalse(m._restore_ps2_save(op, 'device', None))
        m.romm_client.download_save_by_id.assert_not_called()
        self.assertFalse(self.wrong.exists())

    def test_retrobat_only_pcsx2_and_explicit_ludo_paths(self):
        base = self.retrobat()
        self.ra.retroarch_executable = ''
        exe = write(base / 'emulators/pcsx2/pcsx2-qt.exe', b'MZ -gamecfg')
        write(exe.parent / 'portable.ini')
        write(exe.parent / 'inis/PCSX2.ini',
              f'[Folders]\nBios={self.bios.parent}\nMemoryCards={self.ps2 / "pcsx2/memcards"}\n'.encode())
        self.settings.config['Emulators']['pcsx2_path'] = str(exe)
        self.assertIsNone(self.play()[1])
        self.assertTrue(self.card.is_file())
        self.settings.config['Download'] = {'save_directory': str(self.saves)}
        self.assertIsNone(self.play()[1])
        self.assertTrue((self.saves / self.card.name).is_file())
        self.settings.config['Download']['save_directory'] = str(self.wrong)
        self.assertEqual(self.ra._pcee2_card_home(self.rom, 'pcsx2'), self.card)
        self.ra._profile_save_dirs = lambda: {'saves': base / 'User2', 'states': base / 'User2/States'}
        self.assertIsNone(self.play()[1])
        self.assertTrue((base / 'User2/ps2/Game.ps2').is_file())
        self.assertFalse(self.wrong.exists())

    def test_retrobat_watch_reconcile_and_version_restore_ignore_foreign_names(self):
        self.retrobat()
        self.settings.config['Download'] = {
            'save_directory': str(sync_core.library_dir() / 'saves'),
            'state_directory': str(self.wrong / 'libretro.mgba')}
        self.assertIsNone(self.ra.align_saves_with_emulator())
        foreign = write(self.wrong / 'Game.ps2', b'other console')
        state = write(self.wrong / 'libretro.mgba/Game.state1', b'other state')
        states = self.ps2 / 'libretro.pcsx2'
        write(self.ps2 / 'pcsx2/memcards/Mcd001.ps2', b'family')
        m = self.manager(save_zip())
        game = m.get_games()[0]
        with patch.object(sync_core, 'Observer', create=True) as observer:
            m.start_file_monitoring()
            watched = {(args[0].save_type, Path(args[1]), kw['recursive'])
                       for args, kw in observer.return_value.schedule.call_args_list}
        self.assertIn(('saves', self.ps2, False), watched)
        self.assertIn(('states', states, False), watched)
        cfg = self.cfg.read_bytes()
        self.assertEqual(m.reconcile_game_saves(game), '')
        self.assertEqual(m.reconcile_game_states(game), '')
        self.assertEqual(self.cfg.read_bytes(), cfg)
        self.ra.get_save_files = lambda: {'states': [{'path': str(state), 'name': state.name}]}
        entry = {'id': 8, 'file_name': state.name}
        dest, _ = self.ra.resolve_restore_dest(game, entry, 'states')
        self.assertEqual(dest, states)
        incoming = self.root / 'private.ps2'
        ps2_memcard.restore_zip(str(incoming), save_zip(), 'SCUS-97490')
        m = self.manager(incoming.read_bytes())
        op = {'rom_id': 7, 'save_id': 8, 'file_name': 'Game.ps2'}
        self.assertTrue(m.is_packed_save_op(op))
        self.assertTrue(m._restore_standalone_save(op, 'device', None))
        self.assertEqual(self.card.read_bytes(), incoming.read_bytes())
        self.assertEqual(foreign.read_bytes(), b'other console')
        self.assertEqual(state.read_bytes(), b'other state')

    def test_retrobat_default_core_and_invalid_configurations(self):
        base = self.retrobat()
        self.templates.write_bytes(b'<savestates><emulator name="libretro" '
                                   b'directory="{{system}}/libretro.{{core}}" '
                                   b'defaultCoreDirectory="{{system}}"/></savestates>')
        write(self.home / 'es_systems.cfg',
              b'<systemList><system><name>ps2</name><emulators><emulator name="libretro">'
              b'<cores><core default="true">pcsx2</core></cores></emulator>'
              b'</emulators></system></systemList>')
        m = self.manager(save_zip())
        game = m.get_games()[0]
        self.assertEqual(m._download_dir('states', game, 'LRPS2'), self.ps2)
        self.assertEqual(m._download_dir('states', game, 'PCEE2', 'pcee2'),
                         self.ps2 / 'libretro.pcee2')
        self.settings.config['Download'] = {'save_directory': str(self.ps2 / 'pcsx2/memcards')}
        self.assertIn('RetroBat', self.play()[1])
        self.settings.config.pop('Download')
        self.templates.write_bytes(b'<savestates><emulator name="libretro" '
                                   b'directory="gba/libretro.mgba"/></savestates>')
        self.assertIn('RetroBat', self.play()[1])
        self.templates.write_bytes(b'<savestates>')
        self.assertIn('es_savestates.cfg', self.play()[1])
        self.assertFalse(self.card.exists())
        other = base.parent / 'Another RetroBat'
        write(other / 'retrobat.exe')
        exe = write(other / 'emulators/pcsx2/pcsx2-qt.exe', b'MZ -gamecfg')
        self.settings.config['Emulators']['pcsx2_path'] = str(exe)
        self.assertIn('same RetroBat', self.play()[1])

    def test_restore_zip_then_raw_card_and_retry_locked_replace(self):
        op = {'rom_id': 7, 'save_id': 8, 'file_name': 'a.zip'}
        m = self.manager(save_zip())
        self.assertTrue(m._restore_ps2_save(op, 'device', None))
        m.romm_client.confirm_save_downloaded.assert_called_once()
        old = self.card.read_bytes()
        incoming = self.root / 'incoming.ps2'
        ps2_memcard.restore_zip(str(incoming), save_zip(b'new'), 'SCUS-97490')
        op['file_name'] = 'Game.ps2'
        m = self.manager(incoming.read_bytes())
        replace = os.replace

        def locked(src, dest):
            if Path(dest) == self.card:
                raise PermissionError('locked')
            return replace(src, dest)

        with patch.object(os, 'replace', locked):
            self.assertFalse(m._restore_ps2_card(op, 'device', None))
        m.romm_client.confirm_save_downloaded.assert_not_called()
        self.assertEqual(self.card.read_bytes(), old)
        self.assertTrue(m._restore_ps2_card(op, 'device', None))
        m.romm_client.confirm_save_downloaded.assert_called_once()
        self.assertEqual(self.card.read_bytes(), incoming.read_bytes())
        self.assertEqual(Path(str(self.card) + '.backup').read_bytes(), old)
        self.assertEqual(self.shared.read_bytes(), b'family')

    def test_do_not_overwrite_shared_card_with_a_game_name(self):
        self.card.parent.mkdir(parents=True)
        ps2_memcard.restore_zip(str(self.card), save_zip(), 'SCUS-97490')
        other = io.BytesIO()
        with zipfile.ZipFile(other, 'w') as z:
            z.writestr('BASLUS-20152SYS/icon.sys', b'other')
        ps2_memcard.restore_zip(str(self.card), other.getvalue(), 'SLUS-20152')
        original = self.card.read_bytes()
        m = self.manager(save_zip(b'remote'))
        op = {'rom_id': 7, 'save_id': 8, 'file_name': 'a.zip'}
        self.assertFalse(m._restore_ps2_save(op, 'device', None))
        m.romm_client.confirm_save_downloaded.assert_not_called()
        self.assertEqual(self.card.read_bytes(), original)


    def test_slot_in_global_ini_is_not_a_sync_target_even_with_one_game(self):
        self.card.parent.mkdir(parents=True)
        ps2_memcard.restore_zip(str(self.card), save_zip(), 'SCUS-97490')
        with self.ini.open('a', encoding='utf-8') as ini:
            ini.write(f'Slot2_Filename = {os.path.relpath(self.card, self.shared.parent)}\n')
        before = self.card.read_bytes()
        m = self.manager(save_zip(b'remote'))
        self.assertFalse(m._restore_ps2_save({'rom_id': 7, 'file_name': 'a.zip'}, 'device', None))
        m.romm_client.download_save_by_id.assert_not_called()
        self.assertIsNone(self.play()[0])
        self.assertEqual(self.card.read_bytes(), before)

    def test_wrong_game_and_concurrent_local_save_are_never_overwritten(self):
        self.card.parent.mkdir(parents=True)
        ps2_memcard.restore_zip(str(self.card), save_zip(), 'SCUS-97490')
        op = {'rom_id': 7, 'save_id': 8, 'file_name': 'Game.ps2'}
        other = io.BytesIO()
        with zipfile.ZipFile(other, 'w') as z:
            z.writestr('BASLUS-20152SYS/icon.sys', b'other')
        incoming = self.root / 'incoming.ps2'
        ps2_memcard.restore_zip(str(incoming), other.getvalue(), 'SLUS-20152')
        original = self.card.read_bytes()
        m = self.manager(incoming.read_bytes())
        self.assertFalse(m._restore_ps2_card(op, 'device', None))
        self.assertEqual(self.card.read_bytes(), original)
        m.romm_client.confirm_save_downloaded.assert_not_called()
        m = self.manager(original)
        download = m.romm_client.download_save_by_id.side_effect

        def local_change(*args, **kwargs):
            write(self.card.with_suffix('.new'), original).replace(self.card)
            return download(*args, **kwargs)

        m.romm_client.download_save_by_id.side_effect = local_change
        self.assertFalse(m._restore_ps2_card(op, 'device', None))
        m.romm_client.confirm_save_downloaded.assert_not_called()
        self.assertFalse(Path(str(self.card) + '.backup').exists())

    def test_pcee2_existing_slot_and_ambiguous_folder_fail_closed(self):
        from romm_sync_engine import windows_pcsx2 as win
        existing = write(self.root / 'System/pcsx2/memcards/Game.ps2', b'private')
        with self.assertRaisesRegex(ValueError, 'different card'):
            win.core_ready(self.ra, self.rom, 'pcee2')
        self.assertEqual(existing.read_bytes(), b'private')
        self.assertEqual(win.content(self.rom.parent), self.rom)
        write(self.rom.parent / 'Another.m3u')
        with self.assertRaisesRegex(ValueError, 'playlist'):
            win.content(self.rom.parent)
        m = self.manager(save_zip())
        m._launch_stems[7] = '../../outside'
        self.assertIsNone(m._ps2_card_path({'rom_id': 7}, self.saves))

    def test_pcee2_no_symlink_permission_keeps_the_private_card(self):
        from romm_sync_engine import windows_pcsx2 as win
        link = self.root / 'System/pcsx2/memcards/Game.ps2'
        link.parent.mkdir(parents=True)
        self.card.parent.mkdir(parents=True)
        ps2_memcard.restore_zip(str(self.card), save_zip(), 'SCUS-97490')
        original = self.card.read_bytes()
        with patch.object(Path, 'symlink_to', side_effect=PermissionError('denied')):
            with self.assertRaisesRegex(ValueError, 'symbolic link'):
                win.link_pcee2(self.card, link)
        self.assertEqual(self.card.read_bytes(), original)
        self.assertFalse(os.path.lexists(link))
        self.assertEqual(self.shared.read_bytes(), b'family')

    def test_sigil_does_not_replace_a_card_if_the_emulator_started(self):
        from romm_sync_engine import unit_channels
        m = self.manager(save_zip())
        m._ps2_sigil = Mock(return_value=({}, []))
        unit = unit_channels.Ps2Unit(m, {'rom_id': 7}, card=self.card)
        self.card.parent.mkdir(parents=True)
        ps2_memcard.restore_zip(str(self.card), save_zip(), 'SCUS-97490')
        original = self.card.read_bytes()

        def during_apply(data, info, layout, name, folder, **kwargs):
            staged = Path(folder) / name
            self.assertNotEqual(self.card, staged)
            ps2_memcard.restore_zip(str(staged), data, 'SCUS-97490')
            windows.pids.return_value = [9876]

        with patch.object(unit_channels.sigil_saves, 'restore', during_apply):
            self.assertIn('in use', unit.restore(save_zip(b'remote'), {}, False))
        self.assertEqual(self.card.read_bytes(), original)
        m._record_synced.assert_not_called()


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    # Local runs can opt into a second volume without changing the host environment.
    import argparse
    options = argparse.ArgumentParser(add_help=False)
    options.add_argument('--second-temp', type=Path)
    args, remaining = options.parse_known_args()
    if args.second_temp is not None:
        if not args.second_temp.is_absolute() or not args.second_temp.is_dir():
            options.error('--second-temp must be an existing absolute directory')
        os.environ['LUDO_PS2_TEST_SECOND_TEMP'] = str(args.second_temp)
    unittest.main(argv=[sys.argv[0], *remaining])
