"""RetroBat launcher paths on temporary volumes. No emulators or network."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import (eden_config, switch_emulators, sync_core,  # noqa: E402
                              windows_cemu, windows_emulators, windows_switch,
                              windows_retrobat as bat)


def write(path, text=''):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    return path


class Settings(dict):
    def get(self, section, key, default=''):
        return super().get((section, key), default)


class RetroBat(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name).resolve() / 'RetroBat'
        self.saves = root.parent / 'Özel kayıtlar'
        self.saves.mkdir()
        self.bios = root / 'bios'
        self.bios.mkdir(parents=True)
        write(root / 'retrobat.exe')
        self.home = root / 'config'
        self.cfg = write(root / 'emulationstation/emulatorLauncher.cfg',
                         f'saves={self.saves}\nhome=..\\config\nbios=..\\bios\n')
        self.templates = write(self.home / 'es_savestates.cfg',
                               '<savestates><emulator name="libretro">'
                               '<directory>{{system}}/libretro.{{core}}</directory>'
                               '</emulator></savestates>')
        self.systems = write(self.home / 'es_systems.cfg', '<systemList>' + ''.join(
            f'<system><name>{slug}</name><emulators><emulator name="libretro">'
            '<cores><core>mgba</core><core>gpsp</core></cores></emulator></emulators></system>'
            for slug in ('gb', 'gba')) + '</systemList>')
        self.settings = Settings()
        self.exe = self.binary('retroarch')
        self.settings['RetroArch', 'custom_path'] = str(self.exe)
        self.wrong = root / 'saves/snes'
        self.settings['Download', 'save_directory'] = str(self.wrong)
        self.ra_cfg = write(self.exe.parent / 'retroarch.cfg',
                            f'savefile_directory = "{self.wrong}"\n'
                            f'savestate_directory = "{self.wrong}"\n'
                            'sort_savefiles_by_content_enable = "true"\n'
                            'sort_savestates_enable = "true"\n')
        for core in ('mgba', 'gpsp', 'dolphin', 'flycast'):
            write(self.exe.parent / 'cores' / (core + '_libretro.dll'))
        for ctx in (patch.object(sync_core, 'IS_WINDOWS', True),
                    patch.object(switch_emulators, 'IS_WINDOWS', True),
                    patch.object(sync_core, 'library_dir', return_value=root / 'library'),
                    patch.dict(os.environ, {'APPDATA': str(root), 'USERPROFILE': str(root)})):
            ctx.start()
            self.addCleanup(ctx.stop)
        ra = self.ra = sync_core.RetroArchInterface.__new__(sync_core.RetroArchInterface)
        ra.settings = self.settings
        ra.bios_manager = None
        ra._init_bios_manager = lambda: None
        ra.save_state_on_quit = None
        ra._profile_save_dirs = lambda: None
        ra._menu_toggle_combo = lambda: ''
        ra._info_dir_override = lambda *args: ''
        ra._gamescope_running = lambda: False
        ra.standalone_emulator_status = lambda *args: {}
        ra._resolve_installation()
        self.games = [{'rom_id': i, 'name': 'Same', 'platform_slug': slug,
                       'platform': slug, 'romm_data': {'fs_name_no_ext': 'Same'},
                       'local_path': str(write(root / 'roms' / slug / ('Same.' + slug)))}
                      for i, slug in enumerate(('gb', 'gba'), 1)]
        m = self.m = sync_core.AutoSyncManager.__new__(sync_core.AutoSyncManager)
        m.settings, m.retroarch = self.settings, ra
        m.log = Mock()
        m.get_games = lambda: self.games
        m._launch_stems = {}
        m._launch_aliases = {'Same': 1}

    def binary(self, name):
        return write(self.root / 'emulators' / name / (name + '.exe'))

    def launch(self, game, core=None):
        cmd, err = self.ra.build_launch_command(game['local_path'], game['platform'], core,
                                                platform_slug=game['platform_slug'])
        self.assertIsNone(err)
        return Path(cmd[cmd.index('--appendconfig') + 1]).read_text(encoding='utf-8')

    def test_game_core_bios_overlay_and_restore_use_local_paths(self):
        game = self.games[1]
        bios = self.root / 'Game BIOS'
        bios.mkdir()
        write(self.home / 'es_settings.cfg',
              '<config><string name="gba.core" value="mgba"/>'
              '<string name="gba[&quot;Same.gba&quot;].core" value="gpsp"/>'
              f'<string name="gba[&quot;Same.gba&quot;].bios_overrides" value="{bios}"/></config>')
        before = self.ra_cfg.read_bytes()
        self.assertEqual(self.ra.save_dirs, {'saves': self.saves, 'states': self.saves})
        overlay = self.launch(game)
        base = self.saves / 'gba'
        states = base / 'libretro.gpsp'
        for key, value in [('savefile_directory', base), ('savestate_directory', states),
                           ('system_directory', bios), ('sort_savefiles_enable', 'false'),
                           ('sort_savestates_enable', 'false')]:
            self.assertIn(f'{key} = "{value}"', overlay)
        self.assertEqual(self.m._download_dir('states', game, 'foreign'), states)
        self.assertEqual(self.m._download_dir('saves', game, 'foreign'), base)
        self.assertEqual(self.m.state_location_for_game(game), (states, states, 'Same'))
        self.assertFalse(self.wrong.exists())
        self.assertEqual(before, self.ra_cfg.read_bytes())
        self.settings['CoreOverrides', 'gba'] = 'mgba'
        self.assertIn(str(base / 'libretro.mgba'), self.launch(game))
        self.assertEqual(self.m._download_dir('states', game, 'gpsp'), base / 'libretro.mgba')

    def test_same_name_is_scoped_before_alias_and_restore(self):
        a, b = self.games
        for game in self.games:
            self.launch(game, 'mgba')
        first = write(self.saves / 'gb/Same.srm', 'first')
        second = write(self.saves / 'gba/Same.srm', 'second')
        first_state = write(first.parent / 'libretro.mgba/Same.state1')
        write(self.saves / 'gba/standalone/Same.srm')
        write(self.saves / 'gba/MemoryCardA.USA.raw')
        write(self.saves / 'gba/Same.ps2')
        write(self.saves / 'xbox/Same.srm')
        files = self.ra.get_save_files()
        self.assertEqual({Path(f['path']) for f in files['saves']}, {first, second})
        self.assertEqual([Path(f['path']) for f in files['states']], [first_state])
        for game, path in [(a, first), (b, second), (a, first_state)]:
            self.assertEqual(self.m.find_rom_id_for_save_file(path), game['rom_id'])
        dest, name = self.ra.resolve_restore_dest(b, {'file_name': 'Same.state1'},
                                                  'states', as_copy=True)
        self.assertEqual((dest, name), (second.parent / 'libretro.mgba', 'Same.state1'))
        self.assertEqual(self.m.reconcile_game_saves(b), '')
        self.assertEqual(self.m.reconcile_game_states(b), '')
        with patch.object(sync_core, 'Observer', create=True) as observer:
            self.m.start_file_monitoring()
            watched = {(args[0].save_type, Path(args[1]), kw['recursive'])
                       for args, kw in observer.return_value.schedule.call_args_list}
        self.assertIn(('saves', second.parent, False), watched)
        self.assertIn(('states', first_state.parent, False), watched)
        self.assertFalse(any(rec or folder == self.saves for _, folder, rec in watched))

    def test_default_state_folder_custom_profile_and_special_cores(self):
        self.templates.write_text('<savestates><emulator name="libretro" '
                                  'directory="{{system}}/States/{{emulator}}.{{core}}" '
                                  'defaultCoreDirectory="{{system}}"/></savestates>')
        self.assertEqual(self.m._download_dir('states', self.games[1], '', 'mgba'),
                         self.saves / 'gba')
        self.assertEqual(self.m._download_dir('states', self.games[1], '', 'gpsp'),
                         self.saves / 'gba/States/libretro.gpsp')
        self.settings['Download', 'save_directory'] = str(self.root / 'Custom')
        self.assertEqual(self.m._download_dir('saves', self.games[0], '', 'mgba'),
                         self.root / 'Custom/gb')
        self.ra._profile_save_dirs = lambda: {'saves': self.root / 'A', 'states': self.root / 'B'}
        for slug, core, path in [('ngc', 'dolphin', 'gamecube/dolphin-emu'),
                                 ('wii', 'dolphin', 'wii/dolphin-emu'),
                                 ('dc', 'flycast', 'dreamcast'), ('3ds', 'citra', '3ds'),
                                 ('amiga', 'amiberry', 'amiga500/LR-amiberry'),
                                 ('genesis', 'genesis_plus_gx', 'megadrive')]:
            layout = bat.for_game(self.ra, {'platform_slug': slug}, core)
            self.assertEqual(layout.saves, self.root / 'A' / path)
            self.assertTrue(layout.states.is_relative_to(self.root / 'B'))
        self.assertIsNone(self.m._download_dir('saves', {'platform_slug': 'arcade'}, '', 'mame'))

    def test_bad_template_detached_drive_and_missing_game_do_not_fall_back(self):
        game = self.games[0]
        for value in ('gba/{{system}}', '{{system}}/../gba', '{{system}}/{{unknown}}', 'C:/gb'):
            write(self.templates, f'<savestates><emulator name="libretro" directory="{value}"/></savestates>')
            with self.assertRaises(ValueError):
                self.m._download_dir('states', game, '', 'mgba')
        op = {'rom_id': 1, 'file_name': 'Same.srm'}
        self.assertIs(self.m._resolve_download_target(op, self.wrong), sync_core.DEFER_DOWNLOAD)
        write(self.cfg, 'saves=../missing\n')
        self.assertEqual(self.ra.find_retroarch_dirs(), {})
        self.assertEqual(self.ra.get_save_files(), {})
        self.assertIs(self.m._resolve_download_target(op, self.wrong), sync_core.DEFER_DOWNLOAD)
        self.assertFalse(self.wrong.exists())

    def test_edited_settings_during_version_restore_preserve_progress(self):
        local = write(self.saves / 'gb/Same.srm', 'mine')
        client = Mock()

        def receive(save_id, kind, dest, **kwargs):
            write(dest, 'incoming')
            write(self.cfg, 'saves=../offline\n')
            return True

        client.download_save_by_id.side_effect = receive
        result = self.ra.restore_save_version(client, self.games[0],
                                              {'file_name': 'Same.srm', 'id': 9}, 'saves')
        self.assertTrue(client.download_save_by_id.called)
        self.assertFalse(result['success'])
        self.assertEqual(local.read_text(), 'mine')
        self.assertFalse(local.with_suffix('.srm.backup').exists())

    def test_negotiated_transfer_publishes_only_to_unchanged_file_and_drive(self):
        self.m.romm_client = client = Mock()
        op = {'rom_id': 2, 'save_id': 90, 'file_name': 'Same.srm', 'slot': 'autosave'}
        local = write(self.saves / 'gba/Same.srm', 'old')
        self.assertEqual(self.m._resolve_download_target(op, self.wrong), local)

        def pull():
            return self.m._download_negotiated(op, local, self.wrong, 'device', 'session')

        for change in ('player', 'drive', 'none'):
            def receive(save_id, kind, pending, **kwargs):
                self.assertIsNone(kwargs.get('device_id'))
                self.assertEqual(kwargs['session_id'], 'session')
                write(pending, 'incoming')
                if change == 'player':
                    write(local, 'new progress')
                if change == 'drive':
                    write(self.cfg, 'saves=../offline')
                return True

            client.download_save_by_id.side_effect = receive
            cfg = self.cfg.read_text(encoding='utf-8')
            if change == 'none':
                self.assertTrue(pull())
                self.assertEqual(local.read_text(), 'incoming')
                self.assertEqual(local.with_suffix('.srm.backup').read_text(), 'new progress')
                client.confirm_save_downloaded.assert_called_once_with(
                    90, 'saves', 'device', content_hash=sync_core.RomMClient.compute_content_hash(local))
            else:
                self.assertFalse(pull())
                self.assertEqual(local.read_text(), 'new progress')
                client.confirm_save_downloaded.assert_not_called()
                write(self.cfg, cfg)

    def test_before_launch_transfers_use_the_local_core_and_exact_ids(self):
        self.m.parent_window = None
        self.m.romm_client = client = Mock()
        self.m.last_uploaded = {}
        self.m.upload_debounce = {}
        self.m._save_upload_fingerprints = Mock()
        client.base_url = 'https://romm.invalid'
        client.uploaded_rows = {}
        client.server_features = {}
        response = client.session.get.return_value
        response.status_code = 200
        response.json.return_value = {
            'user_saves': [{'id': 7, 'file_name': 'Same.srm', 'slot': 'autosave'}],
            'user_states': [{'id': 8, 'file_name': 'Same.state1', 'slot': 'slot1',
                             'emulator': 'mgba'}]}

        def receive(save_id, kind, pending, **kwargs):
            write(pending, str(save_id))
            return True

        client.download_save_by_id.side_effect = receive
        self.m.download_saves_for_specific_game(self.games[0], 'mgba')
        expected = self.saves / 'gb'
        self.assertTrue((expected / 'Same.srm').is_file(), self.m.log.mock_calls)
        self.assertEqual((expected / 'Same.srm').read_text(), '7')
        self.assertTrue((expected / 'libretro.mgba/Same.state1').is_file(), self.m.log.mock_calls)
        self.assertEqual((expected / 'libretro.mgba/Same.state1').read_text(), '8')
        self.assertFalse((self.saves / 'gba').exists())
        client.download_save.assert_not_called()

    def test_disabled_or_incompatible_states_never_offer_resume_or_restore(self):
        game = self.games[0]
        write(self.templates, '<savestates><emulator name="libretro" '
              'directory="{{system}}/libretro.{{core}}">'
              '<core name="mgba" system="gb" enabled="false"/>'
              '<core name="gpsp" system="gb" directory="{{system}}/custom"/>'
              '</emulator></savestates>')
        write(self.saves / 'gb/libretro.mgba/Same.state1')
        self.assertNotIn('states', {k for k, _ in bat.scan_roots(self.ra)})
        self.assertEqual(self.m.latest_state_slot(game, 'mgba'), (None, None))
        self.assertIsNone(self.m._download_dir('states', game, '', 'mgba'))
        self.assertIn('savestate_auto_load = "false"', self.launch(game, 'mgba'))
        cmd, error = self.ra.build_launch_command(
            game['local_path'], 'gb', 'mgba', entry_slot=1, platform_slug='gb')
        self.assertIsNone(cmd)
        self.assertIn('does not support', error)
        self.assertEqual(self.m._download_dir('states', game, '', 'gpsp'), self.saves / 'gb/custom')
        self.assertIsNone(self.m._download_dir('states', {'platform_slug': 'wiiu'}, '', 'cemu'))
        self.assertEqual(self.ra.resolve_restore_dest(
            self.games[1], {'file_name': 'Same.state1', 'emulator': 'gpsp'}, 'states'), (None, None))

    def test_changed_channel_directory_never_becomes_a_held_save(self):
        sync, out = Mock(), Mock()
        out.snapshot = {'save': {'id': 17}}
        local = write(self.saves / 'gb/Same.srm', 'local')

        def receive(save_id):
            write(self.cfg, 'saves=../offline')
            return b'incoming'

        sync.api.save_content.side_effect = receive
        result = self.m._write_channel_download(sync, 1, local, out, self.games[0])
        self.assertEqual(result.kind, 'failed')
        sync.finish_download.assert_not_called()
        self.assertEqual(local.read_text(), 'local')

    def test_no_shared_cards_traversal_or_occupied_copy_slots(self):
        for name in ('..', 'a/b.srm', 'c:foo', 'con.srm', 'bad.', 'slot.ps2', 'A.raw'):
            with self.assertRaises(ValueError):
                bat.target(self.saves, name)
        folder = self.saves / 'gb/libretro.mgba'
        for n in range(1, 10):
            state = write(folder / f'Same.state{n}')
        self.assertEqual(self.ra.get_emulator_info_from_path(state)['romm_emulator'], 'mgba')
        self.assertEqual(self.ra.resolve_restore_dest(
            self.games[0], {'file_name': 'Same.state1'}, 'states', as_copy=True), (None, None))

    def test_unsafe_redirections_are_not_scanned_or_restored(self):
        other = self.root / 'External'
        write(other / 'Same.srm')
        try:
            (self.saves / 'gb').symlink_to(other, target_is_directory=True)
            (self.saves / 'ps2').symlink_to(other, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        with self.assertRaises(ValueError):
            bat.for_game(self.ra, self.games[0], 'mgba')
        with self.assertRaises(ValueError):
            bat.ps2(self.ra)
        self.assertEqual(bat.scan_roots(self.ra), {})

    def test_cemu_mlc_and_ryujinx_portable_follow_generator_and_explicit_pin(self):
        cemu, ryu = self.binary('cemu'), self.binary('ryujinx')
        mlc = self.saves / 'wiiu/cemu/mlc01'
        private = self.root / 'Private'
        portable = self.saves / 'switch/ryujinx/portable'
        for path in (mlc, private, portable, ryu.parent / 'portable'):
            path.mkdir(parents=True)
        write(cemu.parent / 'portable/settings.xml', '<content><mlc_path>old</mlc_path></content>')
        self.assertEqual(windows_cemu.install_for(cemu, self.settings).mlc, mlc)
        self.assertEqual(windows_emulators.data_dir('ryujinx', ryu, self.settings), portable)
        with patch('romm_sync_engine.profiles.profiles_in_use', return_value=False):
            self.assertEqual(windows_switch.launch_args('ryujinx', ryu, self.settings),
                             ['-r', str(portable)])
            self.settings['Emulators', 'ryujinx_data_dir'] = str(private)
            self.assertEqual(windows_switch.launch_args('ryujinx', ryu, self.settings),
                             ['-r', str(private)])
        self.settings['Emulators', 'cemu_mlc_dir'] = str(private)
        self.assertEqual(windows_cemu.install_for(cemu, self.settings).mlc, private)

    def test_eden_never_silently_uses_a_different_nand(self):
        data = self.binary('eden').parent / 'user'
        with self.assertRaises(ValueError):
            windows_switch.eden_root(data.parent / 'eden.exe')
        folder = self.saves / 'switch'
        folder.mkdir()
        write(self.home / 'es_settings.cfg', '<config><bool name="switch.yuzu_mutualize" value="true"/></config>')
        with self.assertRaises(ValueError):
            eden_config.save_root(data)
        write(data / 'config/qt-config.ini', f'[Data%20Storage]\nsave_directory={folder.as_posix()}\n')
        self.assertEqual(eden_config.save_root(data), folder / 'user/save')

    def test_reader_storage_is_not_the_emulator_config_or_a_new_launch_spec(self):
        for key, where in [('xemu', 'xbox'), ('xenia', 'xbox360/xenia/content'),
                           ('ppsspp', 'psp/SAVEDATA'), ('vita3k', 'psvita/vita3k'),
                           ('shadps4', 'ps4/shadps4/home')]:
            self.assertEqual(bat.storage(key, self.binary(key)), self.saves / where)
        self.assertEqual(bat.reader(self.ra, 'ppsspp'), self.saves / 'psp/SAVEDATA')
        self.settings['Emulators', 'ppsspp_path'] = str(write(self.root / 'external/ppsspp.exe'))
        self.assertIsNone(bat.reader(self.ra, 'ppsspp'))
        xenia = self.binary('xenia')
        with self.assertRaises(ValueError):
            windows_emulators.data_dir('xenia', xenia, self.settings)
        write(xenia.parent / 'portable.txt')
        self.assertEqual(windows_emulators.data_dir('xenia', xenia, self.settings), xenia.parent)
        exe = self.binary('vita3k')
        write(exe.parent / 'portable/config.yml')
        self.assertEqual(bat.storage('vita3k', exe), exe.parent / 'portable/fs')
        rpc = self.binary('rpcs3')
        self.assertEqual(bat.storage('rpcs3', rpc), rpc.parent / 'dev_hdd0')
        (self.saves / 'ps3/rpcs3').mkdir(parents=True)
        self.assertEqual(bat.storage('rpcs3', rpc), self.saves / 'ps3/rpcs3/dev_hdd0')
        self.assertFalse((self.saves / 'xbox360').exists())
        for key in windows_emulators.READERS:
            self.assertIsNone(sync_core.standalone_spec(key))


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    unittest.main()
