"""Synthetic RetroArch contracts, not evidence of a playable core/version."""

import gzip
import os
from pathlib import Path, PureWindowsPath
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
_home = tempfile.TemporaryDirectory(prefix='ludo-retroarch-tests-', dir=ENGINE)
os.environ.update(HOME=_home.name, USERPROFILE=_home.name,
                  APPDATA=str(Path(_home.name) / 'roaming'),
                  LOCALAPPDATA=str(Path(_home.name) / 'local'))

from romm_sync_engine import retroarch_saves
from romm_sync_engine.sync_core import AutoSyncManager, RetroArchInterface, RomMClient
from romm_sync_engine import save_channels, save_convert, sigil_saves


class RoundtripTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='retroarch-roundtrip-', dir=_home.name)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cfg = self.root / 'retroarch.cfg'
        self.saves, self.states = self.root / 'saves', self.root / 'states'
        self.saves.mkdir()
        self.states.mkdir()
        self.content = self.root / 'roms' / 'Disc set' / 'Game (USA).m3u'
        self.content.parent.mkdir(parents=True)
        self.content.write_text('disc1.chd\n', encoding='utf-8')
        self.cfg.write_text(
            f'savefile_directory = "{self.saves}"\n'
            f'savestate_directory = "{self.states}"\n', encoding='utf-8')
        self.ra = RetroArchInterface.__new__(RetroArchInterface)
        self.ra.save_dirs = {'saves': self.saves, 'states': self.states}
        self.ra.find_retroarch_config_dir = lambda: self.root
        self.ra._profile_save_dirs = lambda: None
        self.ra.get_retroarch_directory_name = lambda core: core
        self.ra.emulator_process_running = lambda: False
        self.manager = AutoSyncManager.__new__(AutoSyncManager)
        self.manager.retroarch = self.ra
        self.manager._launch_stems = {}
        self.manager.log = lambda *args: None
        self.game = {'rom_id': 1, 'local_path': str(self.content), 'platform_slug': 'psx'}

    def override(self, name, text, core='Core A'):
        dest = self.root / 'config' / core / f'{name}.cfg'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding='utf-8')

    def test_layers_and_independent_combined_sorting(self):
        custom = self.root / 'custom states'
        custom.mkdir()
        self.override('Core A', 'sort_savestates_enable = "true"\n')
        self.override('Disc set', 'sort_savestates_by_content_enable = "true"\n')
        self.override('Game (USA)', f'savestate_directory = "{custom}"\n')
        self.assertEqual(self.manager.state_location_for_game(self.game, 'Core A')[1],
                         custom / 'Disc set' / 'Core A')
        self.assertEqual(self.manager._download_dir('saves', self.game, 'Core A'), self.saves)
        self.assertEqual(self.manager._download_dir('states', self.game, 'Core B'), self.states)
        self.manager._core_for_game = lambda game: 'Core A'
        self.assertEqual(self.manager._download_dir('states', self.game, 'Core B'),
                         custom / 'Disc set' / 'Core A')
        before = self.cfg.read_bytes()
        self.ra.effective_save_dirs(self.content, 'Core A')
        self.assertEqual(self.cfg.read_bytes(), before)

    def test_session_profile_and_overrides_disabled(self):
        own = self.root / 'profile'
        own.mkdir()
        self.override('Core A', f'savefile_directory = "{self.states}"\n')
        self.ra._profile_save_dirs = lambda: {'saves': own, 'states': self.states}
        self.assertEqual(self.ra.effective_save_dirs(self.content, 'Core A')['saves'], own)
        self.ra._profile_save_dirs = lambda: None
        with self.cfg.open('a', encoding='utf-8') as f:
            f.write('auto_overrides_enable = "false"\n')
        self.assertEqual(self.ra.effective_save_dirs(self.content, 'Core A')['saves'], self.saves)

    def test_real_launch_member_selects_override(self):
        launched = self.content.with_name('disc1.chd')
        self.manager._launch_content_paths = {1: str(launched)}
        self.override('disc1', 'savestates_in_content_dir = "true"\n')
        self.assertEqual(self.manager._download_dir('states', self.game, 'Core A'),
                         launched.parent)

    def test_two_installations_do_not_share_overrides(self):
        self.override('Core A', f'savefile_directory = "{self.states}"\n')
        other = self.root / 'other-install'
        other.mkdir()
        cfg = other / 'retroarch.cfg'
        cfg.write_text(f'savefile_directory = "{self.saves}"\n', encoding='utf-8')
        dirs = retroarch_saves.effective_directories(
            cfg, self.content, 'Core A', {'saves': self.saves})
        self.assertEqual(dirs['saves'], self.saves)

    def test_invalid_explicit_root_is_not_silently_redirected(self):
        self.override('Core A', f'savefile_directory = "{self.root / "missing"}"\n')
        with self.assertRaisesRegex(ValueError, 'not a directory'):
            self.manager._download_dir('saves', self.game, 'Core A')

    def test_override_discovery_and_independent_battery_parts(self):
        outside = self.root / 'external'
        outside.mkdir()
        self.override('Core A', f'savefile_directory = "{outside}"\n'
                               f'savestate_directory = "{outside}"\n')
        (outside / 'Game (USA).state42').write_bytes(b'state')
        self.ra.effective_save_dirs(self.content, 'Core A')
        self.assertIn('Game (USA).state42',
                      [row['name'] for row in self.ra.get_save_files()['states']])
        self.ra.ensure_content_save_sorting = lambda: False
        (self.saves / 'Game (USA).srm').write_bytes(b'battery')
        (self.saves / 'Game (USA).rtc').write_bytes(b'clock')
        self.manager.reconcile_game_saves(self.game, 'Core A')
        self.assertEqual((outside / 'Game (USA).srm').read_bytes(), b'battery')
        self.assertEqual((outside / 'Game (USA).rtc').read_bytes(), b'clock')
        self.assertTrue(list(self.saves.glob('Game (USA).rtc.local-*')))

    def test_windows_and_portable_path_flavors(self):
        app = PureWindowsPath(r'C:\RetroBat\emulators\retroarch')
        home = PureWindowsPath(r'C:\Users\Player')
        cwd = PureWindowsPath(r'C:\RetroBat')
        expand = lambda value: retroarch_saves.expand_path(value, app, home, cwd)
        self.assertEqual(expand(r':\saves'), app / 'saves')
        self.assertEqual(expand(r'~\states'), home / 'states')
        self.assertEqual(expand(r'..\save data'), cwd / '..' / 'save data')
        self.assertEqual(expand(r'\\server\share\save'), PureWindowsPath(r'\\server\share\save'))
        self.assertEqual(expand(r'D:\saves'), PureWindowsPath(r'D:\saves'))
        with self.assertRaises(ValueError):
            expand('D:saves')
        self.assertEqual(retroarch_saves.expand_path(':/saves', self.root, self.root,
                                                   self.root), self.saves)

    def test_includes_and_whitespace(self):
        self.cfg.write_text('#include "defaults.cfg"\n'
                            'sort_savefiles_enable="0" # own value wins\n', encoding='utf-8')
        (self.root / 'defaults.cfg').write_text(
            'sort_savefiles_enable = "true"\n'
            'sort_savefiles_by_content_enable = "1"\n', encoding='utf-8')
        result = self.ra.effective_save_dirs(self.content, 'Core A')
        self.assertEqual(result['saves'], self.saves / 'Disc set')
        (self.root / 'defaults.cfg').write_text('#include "retroarch.cfg"\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Recursive'):
            self.ra.effective_save_dirs(self.content, 'Core A')

    def test_arbitrary_slots_auto_rtc_and_restore_copy(self):
        for suffix, slot in (('.state', 'quicksave'), ('.state42', 'slot42'),
                             ('.state.auto', 'auto'), ('.rtc', 'rtc')):
            self.assertEqual(RomMClient.get_slot_info('Game' + suffix)[0], slot)
            (self.states / ('Game' + suffix)).write_bytes(b'data')
        found = self.ra.get_save_files()['states']
        self.assertEqual({f['name'] for f in found},
                         {'Game.state', 'Game.state42', 'Game.state.auto'})
        self.assertEqual(self.ra.convert_to_retroarch_filename(
            'Game [2026-11-28_01-00-00].state42', 'states', self.states), 'Game.state42')
        self.assertEqual(self.ra._state_filename_from_slot('Game', 'auto'), 'Game.state.auto')
        self.assertEqual(self.manager._local_save_name(
            1, 'Foreign.rtc', 'rtc', game=self.game), 'Game (USA).rtc')
        for slot in range(1, 11):
            (self.states / f'Game.state{slot}').write_bytes(b'occupied')
        self.ra.get_save_subdir_mode = lambda kind: 'flat'
        self.assertEqual(self.ra.resolve_restore_dest(
            self.game, {'file_name': 'Game.state', 'slot': 'quicksave'}, 'states',
            as_copy=True)[1], 'Game.state11')

    def test_paired_restore_failure_rolls_back_and_keeps_backups(self):
        dest = self.states / 'Game.state.auto'
        png = dest.with_name(dest.name + '.png')
        dest.write_bytes(b'old state')
        png.write_bytes(b'old thumbnail')
        original_replace = os.replace

        def fail_png(src, target):
            if Path(target) == png:
                raise OSError('simulated failed thumbnail replacement')
            return original_replace(src, target)

        with patch.object(retroarch_saves.os, 'replace', side_effect=fail_png):
            with self.assertRaisesRegex(OSError, 'thumbnail'):
                retroarch_saves.replace_artifacts({dest: b'new', png: b'new png'}, backup=True)
        self.assertEqual(dest.read_bytes(), b'old state')
        self.assertEqual(png.read_bytes(), b'old thumbnail')
        self.assertEqual([p.read_bytes() for p in self.states.glob('Game.state.auto.local-*')],
                         [b'old state'])
        self.assertFalse(list(self.states.glob('.ludo-restore-*')))

    def test_version_failed_download_and_running_guard(self):
        dest = self.states / 'Game.state'
        dest.write_bytes(b'old')
        self.ra.get_save_subdir_mode = lambda kind: 'flat'

        class Api:
            calls = 0

            def download_save_by_id(api, *args, **kwargs):
                api.calls += 1
                Path(args[2]).write_bytes(b'partial download')
                return False

        api = Api()
        entry = {'id': 9, 'file_name': 'Game.state', 'slot': 'quicksave'}
        self.assertFalse(self.ra.restore_save_version(api, self.game, entry, 'states')['success'])
        self.assertEqual(dest.read_bytes(), b'old')
        self.ra.emulator_process_running = lambda: True
        self.assertFalse(self.ra.restore_save_version(api, self.game, entry, 'states')['success'])
        self.assertEqual(api.calls, 1)

    def test_compressed_state_and_thumbnail_bank_roundtrip(self):
        raw = b'synthetic state and embedded unrelated data' * 100
        compressed = zlib.compress(raw)
        rzip = b'#RZIPv\x01#' + struct.pack('<IQI', 131072, len(raw), len(compressed)) + compressed
        for codec in (raw, gzip.compress(raw, mtime=0), rzip):
            with self.subTest(codec=codec[:8]):
                dest = self.states / 'Game.state42'
                dest.write_bytes(codec)
                local = save_channels.LocalStates('core', (), self.states, 'Game')
                bank = {'states': {'core': {'42': {'download_path': '/state',
                                                  'screenshot': {'download_path': '/png'}}}}}

                class Api:
                    def download(api, path):
                        return codec if path == '/state' else b'png fixture'

                sync = type('Sync', (), {'api': Api()})()
                self.assertTrue(self.manager._write_channel_states(
                    sync, self.game, local, bank, overwrite=True, backup=True))
                self.assertEqual(dest.read_bytes(), codec)
                self.assertEqual(dest.with_name(dest.name + '.png').read_bytes(), b'png fixture')
        # No screenshot in the new state: do not display the old one's picture.
        bank['states']['core']['42'].pop('screenshot')
        self.manager._write_channel_states(sync, self.game, local, bank, overwrite=True)
        self.assertFalse(dest.with_name(dest.name + '.png').exists())

    def test_missing_thumbnail_does_not_overwrite_state(self):
        dest = self.states / 'Game.state'
        dest.write_bytes(b'old')
        local = save_channels.LocalStates('core', (), self.states, 'Game')
        sync = type('Sync', (), {'api': type('Api', (), {
            'download': lambda api, path: b'new state' if path == '/state' else None})()})()
        bank = {'states': {'core': {'0': {'download_path': '/state',
                                         'screenshot': {'download_path': '/png'}}}}}
        self.assertFalse(self.manager._write_channel_states(
            sync, self.game, local, bank, overwrite=True))
        self.assertEqual(dest.read_bytes(), b'old')

    def test_later_slot_download_failure_leaves_entire_bank_untouched(self):
        dest = self.states / 'Game.state'
        dest.write_bytes(b'old')
        local = save_channels.LocalStates('core', (), self.states, 'Game')
        sync = type('Sync', (), {'api': type('Api', (), {
            'download': lambda api, path: b'new' if path == '/zero' else None})()})()
        bank = {'states': {'core': {'0': {'download_path': '/zero'},
                                    '9': {'download_path': '/nine'}}}}
        self.assertFalse(self.manager._write_channel_states(
            sync, self.game, local, bank, overwrite=True))
        self.assertEqual(dest.read_bytes(), b'old')
        self.assertFalse((self.states / 'Game.state9').exists())

    def test_shared_card_without_game_identity_is_refused(self):
        unit = self.root / 'server.mcd'
        unit.write_bytes(b'MC' + bytes(128 * 1024 - 2))
        local = self.saves / 'Game.srm'
        local.write_bytes(b'unrelated game on local shared card')
        with patch.object(sigil_saves, 'available', return_value=True):
            self.assertFalse(save_convert.convert_into_core(
                unit, local, 'psx', 'pcsx_rearmed', None, log=lambda *args: None))
        self.assertEqual(local.read_bytes(), b'unrelated game on local shared card')
        self.assertTrue(unit.exists())

    def test_channel_conversion_refusal_never_raw_overwrites_local(self):
        local = self.saves / 'Game.srm'
        local.write_bytes(b'local shared data')
        self.manager._core_for_game = lambda game: 'pcsx_rearmed'
        snapshot = {'save': {'id': 1, 'file_name': 'Game.srm', 'emulator': 'duckstation'}}
        out = save_channels.ChannelOutcome('download', snapshot=snapshot)
        sync = type('Sync', (), {'api': type('Api', (), {
            'save_content': lambda api, sid: b'foreign data'})()})()
        with patch.object(save_convert, 'convert_into_core', return_value=False):
            with self.assertRaisesRegex(ValueError, 'conversion refused'):
                self.manager._write_channel_download(sync, 1, local, out, self.game)
        self.assertEqual(local.read_bytes(), b'local shared data')
        self.assertFalse(list(self.saves.glob('.ludo-convert-*')))

    def test_migration_keeps_state_and_its_own_thumbnail_together(self):
        state = self.states / 'Game (USA).state'
        state.write_bytes(b'state')
        png = state.with_name(state.name + '.png')
        png.write_bytes(b'own picture')
        self.override('Core A', 'sort_savestates_enable = "true"\n')
        self.manager.reconcile_game_states(self.game, 'Core A')
        target = self.states / 'Core A' / state.name
        self.assertEqual(target.read_bytes(), b'state')
        self.assertEqual(target.with_name(target.name + '.png').read_bytes(), b'own picture')
        self.assertTrue(list(self.states.glob(state.name + '.local-*')))
        self.assertTrue(list(self.states.glob(png.name + '.local-*')))

    def test_reconcile_never_moves_another_cores_state(self):
        other = self.states / 'Core B'
        other.mkdir()
        foreign = other / 'Game (USA).state'
        foreign.write_bytes(b'incompatible core')
        self.override('Core A', 'sort_savestates_enable = "true"\n')
        self.manager.reconcile_game_states(self.game, 'Core A')
        self.assertEqual(foreign.read_bytes(), b'incompatible core')
        self.assertFalse((self.states / 'Core A' / foreign.name).exists())


if __name__ == '__main__':
    unittest.main()
