"""ES-DE fixture contracts, also executed natively by the Windows CI matrix."""
import json
import os
import shutil
import stat
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path, PureWindowsPath
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_home = tempfile.TemporaryDirectory(prefix='ludo-esde-tests-')
os.environ.update(HOME=_home.name, USERPROFILE=_home.name,
                  LOCALAPPDATA=str(Path(_home.name) / 'local'),
                  APPDATA=str(Path(_home.name) / 'roaming'))
from romm_sync_engine import es_de, paths, profiles
from romm_sync_engine.sync_core import RetroArchInterface

FIXTURE = Path(__file__).parent / 'fixtures' / 'es-de' / 'es_systems.xml'


class EsDeTests(unittest.TestCase):
    def setUp(self):
        processes = patch('psutil.process_iter', return_value=[])
        processes.start()
        self.addCleanup(processes.stop)
        environment = patch.dict(os.environ, {'ESDE_APPDATA_DIR': ''})
        environment.start()
        self.addCleanup(environment.stop)
        self.tmp = tempfile.TemporaryDirectory(prefix='ES-DE space-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.binary = self.root / 'installed'
        self.binary.mkdir()
        self.exe = self.binary / 'ES-DE.exe'
        self.exe.write_bytes(b'fixture, not an executable')
        systems = self.binary / 'resources' / 'systems'
        for platform in ('windows', 'linux'):
            (systems / platform).mkdir(parents=True)
            shutil.copyfile(FIXTURE, systems / platform / 'es_systems.xml')
        self.user = self.root / 'user'
        self.user.mkdir()
        self.install = es_de.resolve(self.exe, home=self.user)
        self.rom = self.install.roms / 'snes' / 'folder' / 'Game & name.sfc'
        self.rom.parent.mkdir(parents=True)
        self.rom.write_bytes(b'completed ROM fixture')
        self.games = [{'id': 42, 'path': str(self.rom),
                       'metadata': {'name': 'Game <&>', 'desc': 'Description'}}]

    def write_settings(self, text):
        settings = self.install.data / 'settings' / 'es_settings.xml'
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text('<?xml version="1.0"?>\n' + text, encoding='utf-8')
        return es_de.resolve(self.exe, home=self.user)

    def write_gamelist(self, text):
        target = self.install.gamelist('snes')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8')
        return target

    def plan(self):
        return es_de.preview(self.install, 'snes', 'fixture-server', self.games)

    def export(self):
        plan = self.plan()
        es_de.commit(plan, plan.token, frontend_closed=True)
        return plan

    def test_installed_portable_and_home_override(self):
        self.assertEqual(self.install.data, self.user / 'ES-DE')
        (self.binary / 'portable.txt').write_bytes(b'')
        portable = es_de.resolve(self.exe, home=self.user)
        self.assertEqual(portable.roms, self.binary / 'ROMs')
        self.assertEqual(portable.data, self.binary / 'ES-DE')
        (self.binary / 'portable.txt').write_bytes(b'..\r\nignored second line')
        self.assertEqual(es_de.resolve(self.exe).home, self.root)
        self.assertEqual(es_de.resolve(self.exe, home_override=self.user).home, self.user)

    def test_invalid_portable_and_disconnected_installation_fail(self):
        for text in ('C:\\Elsewhere', '\\\\server\\share', '/absolute', 'missing'):
            (self.binary / 'portable.txt').write_text(text)
            with self.assertRaises(es_de.EsDeError):
                es_de.resolve(self.exe, home=self.user)
        with self.assertRaises(es_de.EsDeError):
            es_de.resolve(self.binary / 'missing.exe')

    def test_settings_fragments_and_media_roots_are_not_rom_roots(self):
        install = self.write_settings(
            '<string name="ROMDirectory" value="%ESPATH%/../Games" />\n'
            '<string name="MediaDirectory" value="~/my media" />')
        self.assertEqual(install.roms, self.root / 'Games')
        self.assertEqual(install.media, self.user / 'my media')

    def test_windows_drive_unc_and_relative_path_rules(self):
        W = PureWindowsPath
        home, binary = W('C:/Users/Player'), W('F:/ES-DE')
        self.assertEqual(es_de.expand_path('%ESPATH%\\..\\ROMs', home, binary), W('F:/ROMs'))
        self.assertEqual(es_de.expand_path('~/ROMs', home, binary), home / 'ROMs')
        self.assertEqual(es_de.expand_path('//server/share/games', home, binary),
                         W('//server/share/games'))
        for value in ('C:games', '\\games', '%UNKNOWN%/games', '../games'):
            with self.assertRaises(es_de.EsDeError):
                es_de.expand_path(value, home, binary)
        self.assertEqual(es_de.expand_path('../games', home, binary, cwd=binary), W('F:/games'))

    def test_custom_system_replaces_whole_definition_and_first_duplicate_wins(self):
        custom = self.install.data / 'custom_systems' / 'es_systems.xml'
        custom.parent.mkdir(parents=True)
        custom.write_text('<systemList><system><name>snes</name><fullname>Custom SNES</fullname>'
                          '<path>~/Custom</path><extension>.sfc</extension>'
                          '<command label="Custom">%CORE_RETROARCH%/bsnes_libretro.so</command>'
                          '</system><system><name>snes</name><path>~/Ignored</path>'
                          '</system></systemList>')
        self.assertEqual(self.install.system_root('snes'), self.user / 'Custom')
        self.assertEqual(len(self.install.systems()['snes'].findall('command')), 1)

    def test_exclusive_custom_systems_and_malformed_configuration(self):
        custom = self.install.data / 'custom_systems' / 'es_systems.xml'
        custom.parent.mkdir(parents=True)
        custom.write_bytes(b'<loadExclusive />\n' + FIXTURE.read_bytes().split(b'\n', 1)[1])
        self.install.bundled_systems.unlink()
        self.assertEqual(list(self.install.systems()), ['snes'])
        custom.write_text('<systemList><system><name>snes</name></system></systemList>')
        with self.assertRaisesRegex(es_de.EsDeError, 'Incomplete'):
            self.install.systems()
        custom.write_text('<systemList>')
        with self.assertRaisesRegex(es_de.EsDeError, 'Invalid'):
            self.install.systems()

    def test_media_nested_filename_rule_and_relocation(self):
        self.export()
        media = self.install.media_path('snes', self.rom, 'covers', '.png')
        media.parent.mkdir(parents=True)
        media.write_bytes(b'user media, never rewritten by export')
        self.assertEqual(media.relative_to(self.install.media).as_posix(),
                         'snes/covers/folder/Game & name.png')
        relocated = self.root / 'relocated'
        shutil.copytree(self.user, relocated)
        install = es_de.resolve(self.exe, home_override=relocated)
        game = relocated / self.rom.relative_to(self.user)
        games = [{**self.games[0], 'path': str(game)}]
        plan = es_de.preview(install, 'snes', 'fixture-server', games)
        self.assertFalse(plan.changed)
        self.assertEqual(install.media_path('snes', game, 'covers', '.png').read_bytes(),
                         b'user media, never rewritten by export')

    def test_export_preserves_user_fields_overrides_unknown_nodes_and_is_idempotent(self):
        target = self.write_gamelist(
            '<gameList><!-- user note --><alternativeEmulator><label>Alternative</label>'
            '</alternativeEmulator><folder><path>./folder</path><name>Folder</name></folder>'
            '<game><path>./folder/Game &amp; name.sfc</path><name>User name</name>'
            '<favorite>true</favorite><playcount>9</playcount><altemulator>Default</altemulator>'
            '<custom>User extension</custom></game></gameList>')
        plan = self.export()
        self.assertEqual(plan.conflicts, ('42:name',))
        root = ET.parse(target).getroot()
        self.assertEqual(root.findtext('game/name'), 'User name')
        self.assertEqual(root.findtext('game/desc'), 'Description')
        self.assertEqual(root.findtext('game/playcount'), '9')
        self.assertEqual(root.findtext('game/altemulator'), 'Default')
        self.assertEqual(root.findtext('alternativeEmulator/label'), 'Alternative')
        self.assertEqual(root.findtext('game/custom'), 'User extension')
        self.assertIn(b'<!-- user note -->', target.read_bytes())
        self.assertFalse(self.plan().changed)
        self.assertFalse(es_de.commit(self.plan(), self.plan().token, frontend_closed=True))

    def test_user_edits_and_deletion_of_owned_fields_survive_repeated_export(self):
        self.export()
        target = self.install.gamelist('snes')
        root = ET.parse(target).getroot()
        root.find('game/name').text = 'User edit'
        root.find('game').remove(root.find('game/desc'))
        target.write_bytes(ET.tostring(root))
        self.games[0]['metadata'] = {'name': 'Remote change', 'desc': 'Remote change'}
        self.assertEqual(set(self.plan().conflicts), {'42:name', '42:desc'})
        self.export()
        self.assertEqual(ET.parse(target).findtext('game/name'), 'User edit')
        self.assertIsNone(ET.parse(target).find('game/desc'))

    def test_existing_absolute_paths_keep_their_user_metadata_and_override(self):
        root = ET.Element('gameList')
        game = ET.SubElement(root, 'game')
        ET.SubElement(game, 'path').text = str(self.rom)
        ET.SubElement(game, 'name').text = 'Absolute user name'
        ET.SubElement(game, 'altemulator').text = 'Alternative'
        target = self.write_gamelist(ET.tostring(root, encoding='unicode'))
        self.export()
        root = ET.parse(target).getroot()
        self.assertEqual(len(root.findall('game')), 1)
        self.assertEqual(root.findtext('game/path'), str(self.rom))
        self.assertEqual(root.findtext('game/name'), 'Absolute user name')
        self.assertEqual(self.install.core_for_game('snes', self.rom, {'bsnes': '/cores/bsnes.dll'}),
                         'bsnes')

    def test_unqualified_gamelist_paths_use_frontend_cwd_not_the_system_root(self):
        self.write_gamelist(
            '<gameList><game><path>folder/Game &amp; name.sfc</path>'
            '<name>User name</name></game></gameList>')
        with self.assertRaisesRegex(es_de.EsDeError, 'launch working directory'):
            self.plan()
        install = replace(self.install, cwd=self.rom.parent.parent)
        plan = es_de.preview(install, 'snes', 'fixture-server', self.games)
        root = ET.fromstring(plan.after[0])
        self.assertEqual(len(root.findall('game')), 1)
        self.assertEqual(root.findtext('game/path'), 'folder/Game & name.sfc')
        self.assertEqual(root.findtext('game/name'), 'User name')

    def test_stale_preview_source_collision_rename_and_partial_rom_fail(self):
        plan = self.export()
        with self.assertRaises(es_de.EsDeError):
            es_de.preview(self.install, 'snes', 'another-server', self.games)
        duplicate = [{**self.games[0], 'id': 43}]
        with self.assertRaises(es_de.EsDeError):
            es_de.preview(self.install, 'snes', 'fixture-server', duplicate)
        changed = self.rom.with_name('Renamed.sfc')
        changed.write_bytes(b'ROM')
        self.games[0]['path'] = str(changed)
        with self.assertRaises(es_de.EsDeError):
            self.plan()
        plan.target.write_bytes(plan.target.read_bytes() + b'\n')
        with self.assertRaises(es_de.EsDeError):
            es_de.commit(plan, plan.token, frontend_closed=True)
        changed.unlink()
        with self.assertRaises(es_de.EsDeError):
            self.plan()

    def test_backup_failed_second_write_and_rollback(self):
        self.export()
        self.games[0]['metadata']['name'] = 'New remote value'
        plan = self.plan()
        atomic = es_de._atomic

        def fail_ledger(path, data):
            if path.name == '.ludo-esde.json' and data == plan.after[1]:
                raise OSError('fixture disk failure')
            return atomic(path, data)

        with patch.object(es_de, '_atomic', side_effect=fail_ledger):
            with self.assertRaisesRegex(OSError, 'disk failure'):
                es_de.commit(plan, plan.token, frontend_closed=True)
        self.assertEqual(tuple(es_de._read(p) for p in es_de._targets(plan.target)), plan.before)
        self.assertFalse(plan.target.with_name('.ludo-esde-pending.json').exists())
        es_de.commit(plan, plan.token, frontend_closed=True)
        es_de.rollback(plan.target, frontend_closed=True)
        self.assertEqual(tuple(es_de._read(p) for p in es_de._targets(plan.target)), plan.before)

    def test_interrupted_transaction_requires_explicit_recovery(self):
        self.export()
        self.games[0]['metadata']['name'] = 'Updated'
        plan = self.plan()
        pending = plan.target.with_name('.ludo-esde-pending.json')
        pending.write_text(json.dumps({'version': 1, 'before': [p.hex() for p in plan.before],
                                       'after': [p.hex() for p in plan.after]}))
        plan.target.write_bytes(plan.after[0])
        with self.assertRaisesRegex(es_de.EsDeError, 'Interrupted'):
            self.plan()
        es_de.rollback(plan.target, frontend_closed=True)
        self.assertEqual(plan.target.read_bytes(), plan.before[0])
        self.assertFalse(pending.exists())

    def test_rollback_refuses_foreign_edits_and_live_frontend(self):
        plan = self.export()
        plan.target.write_bytes(plan.target.read_bytes() + b'\n<!-- user edit -->')
        with self.assertRaisesRegex(es_de.EsDeError, 'frontend edit'):
            es_de.rollback(plan.target, frontend_closed=True)
        with self.assertRaises(es_de.EsDeError):
            es_de.commit(plan, plan.token)
        with patch('psutil.process_iter', return_value=[
                SimpleNamespace(info={'name': 'ES-DE.exe'})]):
            with self.assertRaisesRegex(es_de.EsDeError, 'running'):
                es_de.commit(plan, plan.token, frontend_closed=True)

    def test_native_lock_contention_and_failed_staging_leave_original_files(self):
        plan = self.export()
        lock = es_de.ProcessLock(plan.target.with_name('.ludo-esde.lock'))
        self.assertTrue(lock.acquire())
        try:
            with self.assertRaisesRegex(es_de.EsDeError, 'Another'):
                es_de.commit(plan, plan.token, frontend_closed=True)
        finally:
            lock.release()
        filenames = {path.name for path in plan.target.parent.iterdir()}
        with patch.object(os, 'fsync', side_effect=OSError('fixture fsync failure')):
            with self.assertRaisesRegex(OSError, 'fsync'):
                es_de._atomic(plan.target, b'incomplete')
        self.assertEqual(plan.target.read_bytes(), plan.after[0])
        self.assertEqual({path.name for path in plan.target.parent.iterdir()}, filenames)

    def test_schema_escaping_and_rejection_of_legacy_media_and_unsafe_paths(self):
        plan = self.export()
        self.assertEqual(ET.parse(plan.target).findtext('game/name'), 'Game <&>')
        self.games[0]['metadata'] = {'image': 'legacy.png'}
        with self.assertRaises(es_de.EsDeError):
            self.plan()
        for metadata in ({'rating': 'nan'}, {'releasedate': '20261128'},
                         {'name': 'invalid\x01'}):
            self.games[0]['metadata'] = metadata
            with self.assertRaises(es_de.EsDeError):
                self.plan()
        self.games[0]['metadata'] = {'name': 'valid'}
        root = ET.parse(plan.target).getroot()
        ET.SubElement(root.find('game'), 'name').text = 'duplicate'
        plan.target.write_bytes(ET.tostring(root))
        with self.assertRaisesRegex(es_de.EsDeError, 'Duplicate'):
            self.plan()
        for info in (SimpleNamespace(st_mode=stat.S_IFLNK),
                     SimpleNamespace(st_mode=stat.S_IFDIR,
                                     st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)):
            with patch.object(Path, 'lstat', return_value=info):
                with self.assertRaisesRegex(es_de.EsDeError, 'Symlink'):
                    es_de._read(plan.target)
        for name in ('../outside', 'CON', 'COM\u00b9', 'snes/elsewhere'):
            with self.assertRaises(es_de.EsDeError):
                self.install.gamelist(name)
        with self.assertRaises(es_de.EsDeError):
            self.install.game_path('snes', self.exe)

    def test_core_overrides_and_unsupported_commands_fail_closed(self):
        available = {'snes9x': '/cores/snes9x.dll', 'bsnes': '/cores/bsnes.dll'}
        self.assertEqual(self.install.core_for_game('snes', self.rom, available), 'snes9x')
        self.write_gamelist(
            '<gameList><alternativeEmulator><label>Alternative</label></alternativeEmulator>'
            '<game><path>./folder/Game &amp; name.sfc</path>'
            '<altemulator>Default</altemulator></game></gameList>')
        self.assertEqual(self.install.core_for_game('snes', self.rom, available), 'snes9x')
        with self.assertRaises(es_de.EsDeError):
            self.install.core_for_game('snes', self.rom, {'bsnes': '/cores/bsnes.dll'})
        self.write_gamelist('<gameList><alternativeEmulator><label>Unknown</label>'
                            '</alternativeEmulator></gameList>')
        with self.assertRaises(es_de.EsDeError):
            self.install.core_for_game('snes', self.rom, available)

    def test_launch_reuses_existing_profile_overlay_and_state_mapping(self):
        ra = RetroArchInterface.__new__(RetroArchInterface)
        ra.settings = SimpleNamespace(get=lambda section, key, default='':
                                      str(self.exe) if (section, key) == ('ES-DE', 'executable')
                                      else default)
        ra.retroarch_executable = str(self.binary / 'retroarch.exe')
        ra.standalone_emulator_status = lambda *args: None
        ra.get_available_cores = lambda: {'snes9x': '/cores/snes9x.dll'}
        ra._gamescope_running = lambda: False
        ra.find_retroarch_config_dir = lambda: str(self.root / 'ra-config')
        ra._core_dir_override = lambda core: None
        ra._menu_toggle_combo = lambda: None
        ra._unconfigured_tree = lambda: False
        ra.ensure_content_save_sorting = lambda: None
        for method in ('_ensure_per_game_vmu', '_ensure_ps2_bios',
                       '_ensure_ps2_memcards', '_ensure_pcee2_card'):
            setattr(ra, method, lambda *args: None)
        with patch.object(es_de, 'from_settings', return_value=self.install):
            for profile in ('player-one', 'player-two'):
                with patch.object(paths, '_profile', profile):
                    cmd, error = ra.build_launch_command(self.rom, 'Super Nintendo',
                                                        entry_slot=3, platform_slug='snes')
                    self.assertIsNone(error)
                    self.assertEqual(cmd[cmd.index('-L') + 1], '/cores/snes9x.dll')
                    self.assertEqual(cmd[-2:], ['--entryslot', '3'])
                    overlay = Path(cmd[cmd.index('--appendconfig') + 1]).read_text()
                    own = profiles.save_dirs(profile)
                    self.assertIn(str(own['saves']), overlay)
                    self.assertIn(str(own['states']), overlay)
            ra.get_core_override = lambda slug: 'snes9x'
            cmd, error = ra.build_launch_command(self.exe, 'Super Nintendo', platform_slug='snes')
            self.assertIsNone(error)
            self.assertEqual(cmd[cmd.index('-L') + 1], '/cores/snes9x.dll')

    def test_preview_uses_one_snapshot_and_refuses_a_later_frontend_edit(self):
        target = self.write_gamelist(
            '<gameList><game><path>./folder/Game &amp; name.sfc</path>'
            '<name>Before</name></game></gameList>')
        read = es_de._read

        def edit_after_read(path):
            data = read(path)
            if path.name == '.ludo-esde.json':
                target.write_bytes(target.read_bytes().replace(b'Before', b'After'))
            return data

        with patch.object(es_de, '_read', side_effect=edit_after_read):
            plan = self.plan()
        self.assertEqual(ET.fromstring(plan.after[0]).findtext('game/name'), 'Before')
        with self.assertRaisesRegex(es_de.EsDeError, 'changed after preview'):
            es_de.commit(plan, plan.token, frontend_closed=True)
        self.assertEqual(ET.parse(target).findtext('game/name'), 'After')

    def test_preview_approval_is_bound_to_the_installation_destination(self):
        plan = self.plan()
        relocated = self.root / 'other-installation'
        shutil.copytree(self.user, relocated)
        install = es_de.resolve(self.exe, home_override=relocated)
        games = [{**self.games[0], 'path': str(relocated / self.rom.relative_to(self.user))}]
        other = es_de.preview(install, 'snes', 'fixture-server', games)
        self.assertEqual(plan.after, other.after)
        with self.assertRaisesRegex(es_de.EsDeError, 'preview changed'):
            es_de.commit(other, plan.token, frontend_closed=True)
        self.assertFalse(other.target.exists())

    def test_windows_case_aliases_preserve_user_fields_and_reject_duplicate_ownership(self):
        self.write_gamelist(
            '<gameList><game><path>./folder/GAME &amp; NAME.SFC</path>'
            '<name>User name</name><altemulator>Alternative</altemulator></game></gameList>')
        install = replace(self.install, home=PureWindowsPath('C:/Users/Player'))
        with patch.object(es_de.Installation, 'system_root', return_value=self.rom.parent.parent):
            plan = es_de.preview(install, 'snes', 'fixture-server', self.games)
            root = ET.fromstring(plan.after[0])
            self.assertEqual(len(root.findall('game')), 1)
            self.assertEqual(root.findtext('game/name'), 'User name')
            self.assertEqual(install.core_for_game('snes', self.rom, {'bsnes': 'core'}), 'bsnes')
            duplicate = self.games + [{**self.games[0], 'id': 43}]
            with self.assertRaisesRegex(es_de.EsDeError, 'another RomM game'):
                es_de.preview(install, 'snes', 'fixture-server', duplicate)

    def test_malformed_ledgers_and_journals_fail_without_mutating_metadata(self):
        plan = self.export()
        ledger = plan.target.with_name('.ludo-esde.json')
        for invalid in ([], {'version': 1, 'source': 'fixture-server', 'games': []},
                        {'version': 1, 'source': 'fixture-server', 'games': {'42': None}}):
            ledger.write_text(json.dumps(invalid))
            with self.assertRaisesRegex(es_de.EsDeError, 'ledger'):
                self.plan()
            self.assertEqual(plan.target.read_bytes(), plan.after[0])
        ledger.write_bytes(plan.after[1])
        pending = plan.target.with_name('.ludo-esde-pending.json')
        for invalid in ([], {'version': 1, 'before': [], 'after': []},
                        {'version': 1, 'before': ['', ''], 'after': ['bad', '']},
                        {'version': 1, 'before': ['3c6261643e', ''], 'after': ['', '']}):
            pending.write_text(json.dumps(invalid))
            with self.assertRaises(es_de.EsDeError):
                es_de.rollback(plan.target, frontend_closed=True)
            self.assertEqual(plan.target.read_bytes(), plan.after[0])
            self.assertEqual(ledger.read_bytes(), plan.after[1])
            self.assertTrue(pending.exists())

    def test_sharing_violation_and_failed_recovery_keep_an_explicit_journal(self):
        self.export()
        self.games[0]['metadata']['name'] = 'Updated'
        plan = self.plan()
        atomic = es_de._atomic

        def locked_ledger(path, data):
            if path.name == '.ludo-esde.json':
                raise PermissionError('fixture Windows sharing violation')
            return atomic(path, data)

        with patch.object(es_de, '_atomic', side_effect=locked_ledger):
            with self.assertRaisesRegex(PermissionError, 'sharing violation'):
                es_de.commit(plan, plan.token, frontend_closed=True)
        with self.assertRaisesRegex(es_de.EsDeError, 'Interrupted'):
            self.plan()
        es_de.rollback(plan.target, frontend_closed=True)
        self.assertEqual(plan.target.read_bytes(), plan.before[0])
        self.assertFalse(plan.target.with_name('.ludo-esde-pending.json').exists())

    def test_backup_staging_failure_does_not_destroy_the_last_rollback(self):
        self.export()
        self.games[0]['metadata']['name'] = 'Updated'
        plan = self.plan()
        backup = plan.target.with_name('.ludo-esde-backup.json')
        original = backup.read_bytes()
        atomic = es_de._atomic

        def fail_backup(path, data):
            if path == backup:
                raise OSError('fixture backup write failure')
            return atomic(path, data)

        with patch.object(es_de, '_atomic', side_effect=fail_backup):
            with self.assertRaisesRegex(OSError, 'backup write'):
                es_de.commit(plan, plan.token, frontend_closed=True)
        self.assertEqual(backup.read_bytes(), original)
        es_de.rollback(plan.target, frontend_closed=True)
        self.assertEqual(plan.target.read_bytes(), plan.before[0])
        es_de.rollback(plan.target, frontend_closed=True)
        self.assertFalse(plan.target.exists())

    def test_parent_symlink_cannot_redirect_export_or_rollback(self):
        plan = self.export()
        outside = self.root / 'outside'
        shutil.move(str(plan.target.parent), outside)
        try:
            plan.target.parent.symlink_to(outside, target_is_directory=True)
        except OSError as error:
            self.fail(f'Symlink fixture requires permission: {error}')
        for action in (self.plan, lambda: es_de.commit(plan, plan.token, frontend_closed=True),
                       lambda: es_de.rollback(plan.target, frontend_closed=True)):
            with self.assertRaisesRegex(es_de.EsDeError, 'Symlink'):
                action()
        self.assertEqual((outside / 'gamelist.xml').read_bytes(), plan.after[0])

    def test_unicode_crlf_long_paths_and_invalid_xml_characters(self):
        game = self.rom.parent / ('nested-' * 18) / ('long-' * 18) / '日本語.sfc'
        game.parent.mkdir(parents=True)
        game.write_bytes(b'ROM')
        self.games[0].update(path=str(game), metadata={'name': '日本語', 'desc': 'First\r\nSecond'})
        plan = self.export()
        self.assertEqual(ET.parse(plan.target).findtext('game/name'), '日本語')
        self.assertFalse(self.plan().changed)
        self.assertFalse(self.plan().conflicts)
        ledger_path = plan.target.with_name('.ludo-esde.json')
        ledger = json.loads(ledger_path.read_bytes())
        ledger['games']['42']['fields']['desc'] = 'First\r\nSecond'
        ledger_path.write_text(json.dumps(ledger))
        self.assertFalse(self.plan().conflicts)
        self.games[0]['metadata']['desc'] = 'Updated\r\nDescription'
        self.export()
        self.assertEqual(ET.parse(plan.target).findtext('game/desc'), 'Updated\nDescription')
        for value in ('invalid\ud800', 'invalid\ufffe', 'invalid\uffff'):
            self.games[0]['metadata'] = {'name': value}
            with self.assertRaises(es_de.EsDeError):
                self.plan()
        with self.assertRaisesRegex(es_de.EsDeError, 'absolute'):
            self.install.game_path('snes', 'relative.sfc')

    def test_effective_home_and_legacy_data_are_not_guessed(self):
        with patch.dict(os.environ, {'HOMEDRIVE': 'Z:', 'HOMEPATH': r'\Profiles\Player',
                                     'USERPROFILE': r'C:\Users\Other'}):
            self.assertEqual(es_de._default_home('windows'), r'Z:\Profiles\Player')
        with patch.dict(os.environ, {}, clear=True):
            for platform in ('windows', 'linux'):
                self.assertEqual(es_de._default_home(platform, self.user), str(self.user))
        legacy = self.user / '.emulationstation'
        legacy.mkdir()
        with self.assertRaisesRegex(es_de.EsDeError, 'migration'):
            es_de.resolve(self.exe, home=self.user)
        legacy.rmdir()
        data = self.user / 'custom-data'
        with patch.dict(os.environ, {'ESDE_APPDATA_DIR': '~/custom-data'}):
            self.assertEqual(es_de.resolve(self.exe, home=self.user, platform='linux').data, data)

    def test_unreproducible_commands_and_unverifiable_processes_fail_closed(self):
        systems = self.install.bundled_systems
        for text in ('echo %CORE_RETROARCH%/snes9x_libretro.dll',
                     '%EMULATOR_RETROARCH% -L "%CORE_RETROARCH%/snes9x_libretro.dll %ROM%',
                     '%EMULATOR_RETROARCH% -L %CORE_RETROARCH%/snes9x_libretro.dll %ROM% --appendconfig custom.cfg'):
            root = ET.parse(systems).getroot()
            root.find('system/command').text = text
            systems.write_bytes(ET.tostring(root))
            with self.assertRaises(es_de.EsDeError):
                self.install.core_for_game('snes', self.rom, {'snes9x': 'core'})
        with patch('psutil.process_iter', return_value=[SimpleNamespace(info={'name': None})]):
            with self.assertRaisesRegex(es_de.EsDeError, 'Cannot verify'):
                self.export()

    def test_empty_metadata_and_case_colliding_systems_are_not_overwritten(self):
        target = self.write_gamelist('')
        with self.assertRaisesRegex(es_de.EsDeError, 'Empty'):
            self.plan()
        self.assertEqual(target.read_bytes(), b'')
        root = ET.parse(self.install.bundled_systems).getroot()
        duplicate = ET.fromstring(ET.tostring(root.find('system')))
        duplicate.find('name').text = 'SNES'
        root.append(duplicate)
        self.install.bundled_systems.write_bytes(ET.tostring(root))
        install = replace(self.install, home=PureWindowsPath('C:/Users/Player'))
        with self.assertRaisesRegex(es_de.EsDeError, 'case-insensitive'):
            install.systems()

    def test_media_extensions_and_explicit_configuration_paths_are_validated(self):
        for kind, extension in (('covers', '.pdf'), ('covers', '.webp'),
                                ('videos', '.png'), ('manuals', '.jpg')):
            with self.assertRaises(es_de.EsDeError):
                self.install.media_path('snes', self.rom, kind, extension)
        self.assertEqual(self.install.media_path('snes', self.rom, 'videos', '.mkv').suffix, '.mkv')
        for options in ({'home_override': 'relative'}, {'cwd': 'relative'}):
            with self.assertRaisesRegex(es_de.EsDeError, 'absolute'):
                es_de.resolve(self.exe, **options)
        with self.assertRaisesRegex(es_de.EsDeError, 'absolute'):
            es_de.resolve('relative.exe')


if __name__ == '__main__':
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(EsDeTests))
    _home.cleanup()
    sys.exit(0 if result.wasSuccessful() else 1)
