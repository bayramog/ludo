"""Windows PS4 backend, RetroBat selection, save isolation and transactional restores."""
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, Mock, patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from romm_sync_engine import (shadps4, sync_core, windows_emulators as win,
                              windows_shadps4 as ps)
from test_ps4_saves import SAVE_SFO, TITLE, WORLD, game, save, server_zip, sfo, zar


def write(path, content='x'):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')
    return path


def users(path, *ids):
    write(path, json.dumps({'Users': {'user': [
        {'player_index': 1, 'user_id': uid} for uid in ids]}}))


def archive(extra=None):
    files = {f'{TITLE}/{WORLD}/sce_sys/param.sfo': SAVE_SFO,
             f'{TITLE}/{WORLD}/db/1.ldb': b'cloud'}
    files.update(extra or {})
    return server_zip(io.BytesIO(), files).getvalue()


class Settings(dict):
    def get(self, section, key, default=''):
        return super().get((section, key), default)


class WindowsPS4(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = self.root = Path(tmp.name).resolve()
        self.exe = write(root / 'PS4 İzmir & 東京/renamed.exe')
        self.portable = self.exe.parent / 'user'
        self.accounts = self.portable / 'users.json'
        users(self.accounts, 1002)
        self.game = root / 'roms/Game'
        game(self.game)
        self.home = self.portable / 'home'
        self.saves = self.home / '1002/savedata' / TITLE
        self.other = self.home / '1000/savedata' / TITLE
        self.second = self.home / '1002/savedata/CUSA12345'
        for folder, data in [(self.saves, b'old'), (self.other, b'user'), (self.second, b'game')]:
            save(folder, WORLD, data)
        self.progress = self.saves / WORLD / 'db/1.ldb'
        self.ra = ra = sync_core.RetroArchInterface.__new__(sync_core.RetroArchInterface)
        self.m = m = sync_core.AutoSyncManager.__new__(sync_core.AutoSyncManager)
        self.settings = m.settings = ra.settings = Settings()
        self.settings['Emulators', 'shadps4_path'] = str(self.exe)
        ra.retroarch_executable = ''
        ra.bios_manager = Mock(system_dir=root / 'bios')
        ra.get_available_cores = lambda: {}
        ra.platform_core_map = {}
        ra._retrodeck_core_map_cache = {}
        ra.get_retroarch_config_setting = lambda key, default='': default
        ra._launch_overlay_config = lambda *a, **k: str(write(root / 'overlay.cfg'))
        ra.add_core_system_files = lambda core: None
        ra.find_retroarch_config_dir = lambda: root / 'ra'
        m.retroarch = ra
        m.is_retroarch_running = lambda: False
        m.get_games = lambda: [{'rom_id': 7, 'is_downloaded': True,
                                'platform_slug': 'ps4', 'local_path': str(self.game)}]
        m.log = Mock()
        self.client = m.romm_client = Mock()
        for ctx in (patch.object(sync_core, 'IS_WINDOWS', True),
                    patch.object(sync_core, 'cache_dir', return_value=root / 'cache'),
                    patch.dict(os.environ, APPDATA=str(root / 'Roaming')),
                    patch.object(win, 'pids', return_value=[]),
                    patch.object(ps.profiles, 'profiles_in_use', return_value=False)):
            ctx.start()
            self.addCleanup(ctx.stop)

    def play(self, path=None, core=None):
        return self.ra.build_launch_command(str(path or self.game), 'PlayStation 4',
                                            core, platform_slug='ps4')

    def download(self, change=lambda: None, data=None, tag='shadps4'):
        def fetch(sid, kind, dest, **kwargs):
            self.assertIsNone(kwargs['device_id'])
            dest.write_bytes(data or archive())
            change()
            return True
        self.client.download_save_by_id.side_effect = fetch
        return self.m._restore_folder_save({'rom_id': 7, 'save_id': 11, 'emulator': tag},
                                           'device', 'session')

    def test_eboot_and_overlays(self):
        game(self.game.with_name('Game-UPDATE'), 'gp', INSTALL_DIR_SAVEDATA='CUSA54321')
        game(self.game.with_name('Game-mods'), 'gd', INSTALL_DIR_SAVEDATA='CUSA12345')
        cmd, error = self.play()
        self.assertIsNone(error)
        self.assertEqual(cmd, [str(self.exe), '--fullscreen', 'true', '-g',
                               str(self.game / 'eboot.bin')])
        self.assertEqual(ps.snapshot(self.m, 7).folder, self.second)
        self.assertEqual(ps.working_directory(cmd[0]), self.exe.parent)
        self.assertEqual(ps.content(write(self.root / 'disc.m3u', '#PS4\nroms/Game\n')),
                         self.game / 'eboot.bin')

    def test_child_process_uses_emulator_directory_and_discards_endless_log(self):
        import subprocess
        proc = MagicMock(pid=1, returncode=0)
        proc.poll.return_value = 0
        self.ra._host_subprocess_env = dict
        self.ra._focus_window_after_launch = lambda *a, **k: None
        with patch('subprocess.Popen', return_value=proc) as popen, \
                patch.object(sync_core.proc_watch, 'expect_launch'):
            self.ra.launch_game(self.game, 'PlayStation 4', platform_slug='ps4')
            self.assertEqual(popen.call_args.kwargs['cwd'], str(self.exe.parent))
            self.assertEqual(popen.call_args.kwargs['stdout'], subprocess.DEVNULL)
            self.assertEqual(popen.call_args.kwargs['stderr'], subprocess.DEVNULL)

    def test_zar_and_unsupported_content(self):
        path = self.root / 'PS4 game.zar'
        zar(path, sfo(CATEGORY='gd', TITLE_ID=TITLE))
        self.assertEqual(self.play(path)[0][-1], str(path))
        for name in ('bad.zar', 'file.pkg', 'random.exe', 'broken.m3u'):
            self.assertIsNone(self.play(write(self.root / name))[0])

    def test_default_and_relative_home(self):
        exe = write(self.root / 'bare/shadPS4.exe')
        other = ps.installation(exe, self.settings)
        self.assertEqual(other.root, self.root / 'Roaming/shadPS4')
        self.assertEqual(other.user, '1000')
        self.assertFalse(other.root.exists())
        write(self.portable / 'config.json', '{"General":{"home_dir":"user/home"}}')
        self.assertEqual(win.data_dir('shadps4', self.exe, self.settings), self.portable)
        self.assertEqual(ps.snapshot(self.m, 7).folder, self.saves)
        self.settings['Emulators', 'shadps4_data_dir'] = str(other.root)
        self.assertFalse(self.download())

    def test_invalid_config_never_falls_back(self):
        for value in ('{', '[]', '{"General":{"home_dir":"missing"}}'):
            write(self.portable / 'config.json', value)
            self.assertFalse(self.download())
            self.assertIsNone(self.play()[0])
        self.client.download_save_by_id.assert_not_called()

    def test_retrobat_uses_its_own_home_and_selected_build(self):
        root = self.root / 'RetroBat'
        write(root / 'retrobat.exe')
        self.ra.retroarch_executable = str(write(root / 'emulators/retroarch/retroarch.exe'))
        del self.settings['Emulators', 'shadps4_path']
        base = root / 'emulators/shadps4'
        write(base / 'shadPS4QtLauncher.exe')
        build = write(base / 'launcher/versions/v1/shadPS4.exe')
        write(base / 'launcher/versions.json', json.dumps([
            {'name': 'v1', 'path': 'launcher/versions/v1/shadPS4.exe'},
            {'name': 'v2', 'path': 'launcher/versions/v2/shadPS4.exe'}]))
        home = root / 'saves/ps4/shadps4/home'
        home.mkdir(parents=True)
        write(root / 'emulationstation/.emulationstation/es_settings.cfg',
              '<config><string name="ps4.shadps4_version" value="v2"/>'
              '<string name="ps4[&quot;Game&quot;].shadps4_version" value="v1"/></config>')
        self.assertIsNone(self.play()[0])
        config = base / 'user/config.json'
        write(config, json.dumps({'General': {'home_dir': str(home)}}))
        cmd, err = self.play()
        self.assertIsNone(err)
        self.assertEqual(cmd[0], str(build))
        self.assertEqual(ps.working_directory(cmd[0]), base)
        self.assertEqual(ps.snapshot(self.m, 7).folder, home / '1000/savedata' / TITLE)
        write(config, json.dumps({'General': {'home_dir': str(self.home)}}))
        self.assertFalse(self.download())
        self.client.download_save_by_id.assert_not_called()

    def test_qt_catalog_uses_stable_version_or_requested_build(self):
        root = self.root / 'RetroBat'
        write(root / 'retrobat.exe')
        folder = root / 'emulators/shadps4'
        qt = write(folder / 'shadPS4QtLauncher.exe')
        rows = []
        for version, kind in [('v.0.9.0', 0), ('v.0.13.0', 0), ('Nightly', 1)]:
            path = f'./launcher/versions/{version}/shadPS4.exe'
            write(folder / path)
            rows.append({'type': kind, 'name': version, 'path': path})
        write(folder / 'launcher/versions.json', json.dumps(rows))
        self.assertEqual(ps._backend(qt), folder / rows[1]['path'])
        self.assertEqual(ps._backend(qt, 'pre-release'), folder / rows[2]['path'])
        self.assertEqual(ps._backend(qt, '0.9.0'), folder / rows[0]['path'])
        write(folder / 'launcher/qt_ui.ini',
              '[version_manager]\nversionSelected=' + rows[0]['path'])
        self.assertEqual(ps._backend(qt, 'default'), folder / rows[0]['path'])
        with self.assertRaises(ValueError):
            ps._backend(qt, '1.0.0')

    def test_legacy_toml_needs_migration(self):
        write(self.portable / 'config.toml', 'saveDataPath = ""')
        self.assertFalse(self.download())
        self.client.download_save_by_id.assert_not_called()

    def test_missing_pin_never_switches_to_a_different_install(self):
        self.exe.unlink()
        with patch.object(win, 'candidates', return_value=[str(write(self.root / 'other.exe'))]):
            self.assertIsNone(self.play()[0])
            self.assertFalse(self.download())

    def test_user_selection_and_ludo_profile(self):
        for ids in [(), (1002, 1003), ('../other',), (True,)]:
            users(self.accounts, *ids)
            self.assertFalse(self.download())
        users(self.accounts, 1002)
        ps.profiles.profiles_in_use.return_value = True
        self.assertIsNone(self.play()[0])
        self.settings['Emulators', 'shadps4_user'] = '1002'
        self.assertIsNotNone(self.play()[0])
        self.settings['Emulators', 'shadps4_user'] = '1000'
        self.assertFalse(self.download())
        self.client.download_save_by_id.assert_not_called()

    def test_core_keeps_its_own_user_and_rejects_zar(self):
        self.settings['CoreOverrides', 'ps4'] = 'shadps4'
        self.ra.retroarch_executable = str(write(self.root / 'ra/retroarch.exe'))
        core = write(self.root / 'ra/cores/shadps4_libretro.dll')
        self.ra.get_available_cores = lambda: {'shadps4': str(core)}
        cmd, error = self.play(core='shadps4')
        self.assertIsNone(error)
        self.assertIn(str(core), cmd)
        self.assertTrue(self.download(), self.m.log.call_args)
        saved = self.root / 'bios/shadPS4/home/1000/savedata' / TITLE / WORLD
        self.assertEqual((saved / 'db/1.ldb').read_bytes(), b'cloud')
        self.assertEqual(self.progress.read_bytes(), b'old')
        self.assertEqual(self.play(write(self.root / 'Game.zar'), 'shadps4')[1],
                         shadps4.ZAR_MESSAGE)

    def test_upload_ignores_other_games_and_spares(self):
        save(self.saves, 'sce_bu_' + WORLD, b'spare')
        row, = self.m._ps4_units()
        self.assertEqual(row[:3], ('ps4', 7, TITLE))
        with zipfile.ZipFile(row[3](self.root / 'out.zip')) as z:
            self.assertEqual(z.read(f'{TITLE}/{WORLD}/db/1.ldb'), b'old')
            self.assertTrue(all(n.startswith(f'{TITLE}/{WORLD}/') for n in z.namelist()))
        self.progress.write_bytes(b'new play')
        with self.assertRaises(ValueError):
            row[3](self.root / 'stale.zip')

    def test_interrupted_save_does_not_upload_or_restore(self):
        write(self.saves / WORLD / 'sce_sys/corrupted')
        self.assertEqual(self.m._ps4_units(), [])
        self.assertFalse(self.download())
        self.assertEqual(self.progress.read_bytes(), b'old')
        self.client.confirm_save_downloaded.assert_not_called()

    def test_backup_before_replace_and_confirmation(self):
        self.assertTrue(self.download(), self.m.log.call_args)
        self.client.confirm_save_downloaded.assert_called_once()
        self.assertEqual(self.progress.read_bytes(), b'cloud')
        for path, data in [(self.other, b'user'), (self.second, b'game')]:
            self.assertEqual((path / WORLD / 'db/1.ldb').read_bytes(), data)
        backup, = (self.root / 'cache/save_backups/ps4/1002').glob(f'{TITLE}-*')
        self.assertEqual((backup / WORLD / 'db/1.ldb').read_bytes(), b'old')

    def test_console_wrong_game_and_malformed_members(self):
        self.assertFalse(self.download(tag='ps4'))
        self.client.download_save_by_id.assert_not_called()
        for key in ('sdimg_save', '../escape', 'NUL', 'slot:stream', 'db/1.LDB',
                    'sce_sys/corrupted', 'DB/other'):
            data = archive({f'{TITLE}/{WORLD}/{key}': b'x'})
            self.assertFalse(self.download(data=data), key)
        self.assertFalse(self.download(data=archive().replace(TITLE.encode(), b'CUSA12345')))
        self.client.confirm_save_downloaded.assert_not_called()
        self.assertEqual(self.progress.read_bytes(), b'old')

    def test_open_game_or_switched_player_after_download(self):
        self.assertFalse(self.download(lambda: users(self.accounts, 1000)))
        users(self.accounts, 1002)
        self.assertFalse(self.download(lambda: self.progress.write_bytes(b'just played')))
        self.assertFalse(self.download(lambda: setattr(win.pids, 'return_value', [12])))
        self.assertIsNone(self.play()[0])
        self.client.confirm_save_downloaded.assert_not_called()
        self.assertEqual(self.progress.read_bytes(), b'just played')

    def test_hard_link_never_followed(self):
        os.link(self.other / WORLD / 'db/1.ldb', self.saves / WORLD / 'linked')
        self.assertFalse(self.download())
        self.client.download_save_by_id.assert_not_called()
        self.assertEqual(self.m._ps4_units(), [])

    def test_channel_detects_player_switch_before_confirming(self):
        from romm_sync_engine.unit_channels import Ps4Unit
        unit = Ps4Unit(self.m, self.m.get_games()[0])
        self.assertEqual(unit.stamp(), ('shadps4', None))
        self.assertTrue(unit.occupied({}))
        self.assertFalse(unit.waits([]))
        sync = Mock()
        out = Mock(snapshot={'save': {'id': 21}}, channel='ps4')
        def switch_player(_):
            users(self.accounts, 1000)
            return archive()
        sync.api.save_content.side_effect = switch_player
        self.m._write_unit_channel(sync, 11, unit, out)
        sync.api.save_content.assert_called_once_with(21)
        sync.finish_download.assert_not_called()
        self.assertEqual((self.other / WORLD / 'db/1.ldb').read_bytes(), b'user')

    def test_user_specific_packed_copy(self):
        for uid, expected in [(1002, b'old'), (1000, b'user')]:
            users(self.accounts, uid)
            row, = self.m._ps4_units()
            packed = self.m._pack_folder_unit(*row[:4])
            self.assertIn(str(uid), packed.parts)
            with zipfile.ZipFile(packed) as z:
                self.assertEqual(z.read(f'{TITLE}/{WORLD}/db/1.ldb'), expected)

    def test_recheck_before_swap_and_clean_staging(self):
        real_copy = shadps4.shutil.copytree

        def copy_then_switch(*args, **kwargs):
            result = real_copy(*args, **kwargs)
            users(self.accounts, 1000)
            return result

        with patch.object(shadps4.shutil, 'copytree', side_effect=copy_then_switch):
            self.assertFalse(self.download())
        self.assertFalse(shadps4._part(self.saves).exists())
        self.assertEqual(self.progress.read_bytes(), b'old')
        self.client.confirm_save_downloaded.assert_not_called()

    def test_rollback_if_directory_swap_fails(self):
        rename = os.rename

        def fail(src, dest, *args, **kwargs):
            if src == shadps4._part(self.saves):
                raise PermissionError('busy')
            return rename(src, dest, *args, **kwargs)

        with patch.object(os, 'rename', fail):
            self.assertFalse(self.download())
        self.assertEqual(self.progress.read_bytes(), b'old')
        self.assertFalse(shadps4._aside(self.saves).exists())
        self.client.confirm_save_downloaded.assert_not_called()


if __name__ == '__main__':
    unittest.main()
