"""Read-only Windows manager/portable ES-DE fixtures, runnable without pytest."""

import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine.emudeck import default_settings_path, parse_paths, preview
from romm_sync_engine.frontend_installations import DiscoveryError, Snapshot, resolve_esde
from emudeck_fixture import FIXTURE, directory_link, esde, managed, remove_directory_link


class EmuDeckWindowsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='.emudeck-tests-',
                                                 dir=Path(__file__).parent)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state, self.frontend, self.emulators, self.library = managed(self.root)

    def test_manager_and_portable_esde_are_one_installation(self):
        result = preview(self.state, [self.frontend, self.frontend / '..' / 'Frontend'])
        self.assertEqual(len(result['installations']), 1)
        installation = result['installations'][0]
        self.assertEqual(installation['manager'], 'emudeck')
        self.assertEqual(installation['frontend'], 'es-de')
        self.assertEqual(installation['roots']['roms'], str(self.library / 'roms'))
        self.assertEqual(installation['emulators_root'], str(self.emulators))
        self.assertEqual(installation['retroarch']['roots']['saves'],
                         str(self.root / 'runtime-saves'))
        self.assertTrue(result['read_only'] and result['requires_confirmation'])

    def test_config_update_reset_and_storage_relocation_require_new_preview(self):
        before = preview(self.state)
        unchanged = preview(self.state, previous_revision=before['revision'])
        self.assertFalse(unchanged['changed'])
        custom = self.frontend / 'ES-DE' / 'custom_systems' / 'es_systems.xml'
        custom.parent.mkdir()
        custom.write_text(FIXTURE['custom_systems'], encoding='utf-8')
        updated = preview(self.state, previous_revision=before['revision'])
        self.assertTrue(updated['changed'])
        self.assertEqual(updated['installations'][0]['cores']['gba'][0]['core'], 'gpsp')
        settings = self.frontend / 'ES-DE' / 'settings' / 'es_settings.xml'
        settings.unlink()
        with self.assertRaises(DiscoveryError):
            preview(self.state, previous_revision=updated['revision'])
        managed(self.root, self.root / 'Relocated storage')
        moved = preview(self.state, previous_revision=updated['revision'])
        self.assertTrue(moved['changed'])
        self.assertEqual(moved['installations'][0]['id'], before['installations'][0]['id'])
        self.assertEqual(moved['installations'][0]['roots']['roms'],
                         str(self.root / 'Relocated storage' / 'roms'))

    def test_standalone_and_manager_do_not_borrow_configuration(self):
        standalone = self.root / 'Other ES-DE'
        config = esde(standalone, self.root / 'Other roms', portable_home='../Other profile')
        custom = config / 'custom_systems' / 'es_systems.xml'
        custom.parent.mkdir()
        custom.write_text(FIXTURE['custom_systems'], encoding='utf-8')
        managed_install, other = preview(self.state, [standalone])['installations']
        self.assertNotEqual(managed_install['id'], other['id'])
        self.assertIsNone(other['manager'])
        self.assertEqual(managed_install['cores']['gba'][0]['core'], 'mgba')
        self.assertEqual(other['cores']['gba'][0]['core'], 'gpsp')
        self.assertNotIn('manager_roots', other)
        managed_install['roots']['roms'] = 'not another profile'
        self.assertEqual(preview(self.state)['installations'][0]['roots']['roms'],
                         str(self.library / 'roms'))

    def test_legacy_layout_migrates_without_a_duplicate(self):
        config = self.frontend / 'ES-DE'
        config.rename(self.frontend / '.emulationstation')
        before = preview(self.state)
        self.assertTrue(before['installations'][0]['config_root'].endswith('.emulationstation'))
        (self.frontend / '.emulationstation').rename(config)
        migrated = preview(self.state, previous_revision=before['revision'])
        self.assertTrue(migrated['changed'])
        self.assertEqual(len(migrated['installations']), 1)
        self.assertEqual(migrated['installations'][0]['id'], before['installations'][0]['id'])

    def test_discovery_is_read_only_and_does_not_execute_scripts(self):
        before = {p.relative_to(self.root): p.read_bytes()
                  for p in self.root.rglob('*') if p.is_file()}
        with patch('subprocess.run', side_effect=AssertionError('must not execute')):
            preview(self.state)
        after = {p.relative_to(self.root): p.read_bytes()
                 for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(before, after)

    def test_disagreement_and_missing_runtime_are_explicit(self):
        self.state.write_text(self.state.read_text(encoding='utf-8').replace(
            '$romsPath="$emulationPath/roms"', '$romsPath="$emulationPath/moved"'),
            encoding='utf-8')
        (self.emulators / 'RetroArch' / 'retroarch.cfg').unlink()
        result = preview(self.state)
        self.assertEqual(len(result['diagnostics']), 2)
        self.assertFalse(result['installations'][0]['retroarch']['configured'])
        self.assertIsNone(result['installations'][0]['retroarch']['roots'])

    def test_native_windows_path_literals_without_a_windows_host(self):
        env = {'APPDATA': r'C:\Users\Player\AppData\Roaming',
               'USERPROFILE': r'C:\Users\Player'}
        paths = parse_paths('$esdePath="$env:APPDATA\\EmuDeck\\EmulationStation-DE"\n'
                            "$emulationPath='E:\\Games & saves'\n"
                            '$romsPath="$emulationPath\\roms"\n'
                            "$storagePath='\\\\server\\share\\O''Neil'\n", env)
        self.assertEqual(paths['esdepath'], env['APPDATA'] + r'\EmuDeck\EmulationStation-DE')
        self.assertEqual(paths['romspath'], r'E:\Games & saves\roms')
        self.assertEqual(paths['storagepath'], "\\\\server\\share\\O'Neil")

    def test_unsupported_state_never_becomes_a_success_shaped_guess(self):
        for text in ('$romsPath="$(Get-Location)"',
                     '$romsPath=Join-Path $emulationPath "roms"',
                     '$romsPath="$unknown/roms"',
                     '$romsPath="$savesPath"\n$savesPath="$romsPath"',
                     '$romsPath="`n"',
                     '$romsPath="$env:SECRET"',
                     '$romsPath="a"\n$romsPath="b"'):
            with self.subTest(text=text), self.assertRaises(DiscoveryError):
                parse_paths(text, {})
        with self.assertRaises(DiscoveryError):
            preview(self.root / 'missing.ps1')
        self.state.write_bytes(b'\xff')
        with self.assertRaises(DiscoveryError):
            preview(self.state)

    def test_defaults_and_legacy_state_location(self):
        env = {'APPDATA': str(self.root / 'AppData' / 'Roaming'),
               'USERPROFILE': str(self.root)}
        legacy = self.root / 'EmuDeck' / 'settings.ps1'
        self.assertEqual(default_settings_path(env), legacy)
        current = Path(env['APPDATA']) / 'EmuDeck' / 'settings.ps1'
        current.parent.mkdir(parents=True)
        current.write_text("$romsPath='unused'", encoding='utf-8')
        self.assertEqual(default_settings_path(env), current)
        default_root = Path(env['APPDATA']) / 'EmuDeck'
        # Legacy settings still use vars.ps1's APPDATA-based executable defaults.
        legacy.write_text(f"$romsPath='{self.library / 'roms'}'", encoding='utf-8')
        esde(default_root / 'EmulationStation-DE', self.library / 'roms')
        installation = preview(legacy, env=env)['installations'][0]
        self.assertEqual(installation['emulators_root'], str(default_root / 'Emulators'))

    def test_unsafe_or_incomplete_esde_state_is_rejected(self):
        (self.frontend / 'portable.txt').unlink()
        with self.assertRaises(DiscoveryError):
            preview(self.state)
        (self.frontend / 'portable.txt').write_text('', encoding='utf-8')
        esde(self.frontend, self.library / 'roms', legacy=True)
        with self.assertRaises(DiscoveryError):
            preview(self.state)
        legacy_settings = self.frontend / '.emulationstation' / 'es_settings.xml'
        legacy_settings.unlink()
        settings = self.frontend / 'ES-DE' / 'settings' / 'es_settings.xml'
        for data in (b'', b'<broken', b'<!DOCTYPE config [<!ENTITY x "y">]><config/>'):
            settings.write_bytes(data)
            with self.assertRaises(DiscoveryError):
                preview(self.state)

    def test_inflight_mutation_cannot_return_a_consistent_preview(self):
        snapshot = Snapshot()
        resolve_esde(self.frontend, snapshot)
        (self.frontend / 'portable.txt').write_text('../different-home', encoding='utf-8')
        with self.assertRaises(DiscoveryError):
            snapshot.revision()
        with self.assertRaises(DiscoveryError):
            snapshot.read(self.frontend / 'portable.txt')

    def test_runtime_config_reset_changes_preview_without_rewriting_paths(self):
        before = preview(self.state)
        cfg = self.emulators / 'RetroArch' / 'retroarch.cfg'
        cfg.write_text('savefile_directory = "../../new-saves"\n', encoding='utf-8')
        after = preview(self.state, previous_revision=before['revision'])
        self.assertTrue(after['changed'])
        self.assertEqual(after['installations'][0]['retroarch']['roots'],
                         {'saves': str(self.root / 'new-saves')})

    def test_effective_portable_gamelist_target_is_not_a_storage_guess(self):
        config = self.frontend / 'ES-DE'
        target = self.root / 'Actual gamelists'
        target.mkdir()
        directory_link(config / 'gamelists', target)
        self.assertEqual(preview(self.state)['installations'][0]['gamelists_root'], str(target))

    def test_gamelist_link_retarget_during_preview_is_rejected(self):
        link = self.frontend / 'ES-DE' / 'gamelists'
        first, second = self.root / 'First gamelists', self.root / 'Second gamelists'
        first.mkdir()
        second.mkdir()
        directory_link(link, first)
        snapshot = Snapshot()
        resolve_esde(self.frontend, snapshot)
        remove_directory_link(link)
        directory_link(link, second)
        with self.assertRaises(DiscoveryError):
            snapshot.revision()

    def test_link_retarget_during_final_file_checks_is_rejected(self):
        link = self.frontend / 'ES-DE' / 'gamelists'
        first, second = self.root / 'Before final read', self.root / 'After final read'
        first.mkdir()
        second.mkdir()
        directory_link(link, first)
        snapshot = Snapshot()
        resolve_esde(self.frontend, snapshot)
        read = snapshot._read
        def retarget(path):
            data = read(path)
            if path.name == 'portable.txt':
                remove_directory_link(link)
                directory_link(link, second)
            return data
        with patch.object(snapshot, '_read', side_effect=retarget), self.assertRaises(DiscoveryError):
            snapshot.revision()

    def test_linked_frontend_alias_is_deduplicated_and_retargeting_changes_preview(self):
        alias = self.root / 'ES-DE alias'
        directory_link(alias, self.frontend)
        before = preview(self.state, [alias])
        self.assertEqual(len(before['installations']), 1)
        other = self.root / 'Other frontend'
        esde(other, self.root / 'Other ROMs')
        remove_directory_link(alias)
        directory_link(alias, other)
        after = preview(self.state, [alias], before['revision'])
        self.assertTrue(after['changed'])
        self.assertEqual(len(after['installations']), 2)

    def test_rootless_and_forward_compatible_settings_resolve_portable_home(self):
        config = self.frontend / 'ES-DE' / 'settings' / 'es_settings.xml'
        for text in ('<?xml version="1.0"?>\r\n'
                     '<string name="ROMDirectory" value="~/Games" />\r\n',
                     '<settings><string name="ROMDirectory" value="~/Games" /></settings>'):
            with self.subTest(text=text):
                config.write_text(text, encoding='utf-8')
                roots = preview(self.state)['installations'][0]['roots']
                self.assertEqual(roots['roms'], str(self.frontend / 'Games'))
                self.assertEqual(roots['media'], str(self.frontend / 'ES-DE' / 'downloaded_media'))
        config.write_text('<string name="ROMDirectory" value="" />', encoding='utf-8')
        self.assertEqual(preview(self.state)['installations'][0]['roots']['roms'],
                         str(self.frontend / 'ROMs'))

    def test_portable_marker_reads_only_the_first_line_and_windows_separators(self):
        other_home = self.root / 'Other home'
        esde(self.frontend, self.library / 'roms', portable_home='../Other home')
        (self.frontend / 'ES-DE' / 'settings' / 'es_settings.xml').unlink()
        (self.frontend / 'portable.txt').write_bytes(b'..\\Other home\r\nignored second line\r\n')
        installation = preview(self.state)['installations'][0]
        self.assertEqual(installation['config_root'], str(other_home / 'ES-DE'))
        for data in ('../Other home'.encode('utf-16'), b'\xef\xbb\xbf../Other home'):
            (self.frontend / 'portable.txt').write_bytes(data)
            with self.assertRaises(DiscoveryError):
                preview(self.state)

    def test_legacy_flat_settings_migrate_without_changing_installation_identity(self):
        current = self.frontend / 'ES-DE'
        legacy = self.frontend / '.emulationstation'
        current.rename(legacy)
        (legacy / 'settings' / 'es_settings.xml').rename(legacy / 'es_settings.xml')
        before = preview(self.state)
        legacy.rename(current)
        (current / 'es_settings.xml').rename(current / 'settings' / 'es_settings.xml')
        after = preview(self.state, previous_revision=before['revision'])
        self.assertTrue(after['changed'])
        self.assertEqual(after['installations'][0]['id'], before['installations'][0]['id'])

    def test_relative_and_invalid_windows_paths_never_become_guessed_roots(self):
        config = self.frontend / 'ES-DE' / 'settings' / 'es_settings.xml'
        for value in ('relative/roms', 'C:roms', '\\roms', 'NUL', 'CON.txt',
                      'bad:name', 'trailing.', 'trailing ', '\\\\.\\PhysicalDrive0'):
            with self.subTest(value=value), self.assertRaises(DiscoveryError):
                escaped = value.replace('&', '&amp;').replace('"', '&quot;')
                config.write_text(f'<string name="ROMDirectory" value="{escaped}" />',
                                  encoding='utf-8')
                preview(self.state)

    def test_utf16_manager_state_and_xml_are_read_without_rewriting(self):
        config = self.frontend / 'ES-DE' / 'settings' / 'es_settings.xml'
        for path in (self.state, config):
            path.write_bytes(path.read_text(encoding='utf-8').encode('utf-16'))
        before = (self.state.read_bytes(), config.read_bytes())
        self.assertEqual(preview(self.state)['installations'][0]['roots']['roms'],
                         str(self.library / 'roms'))
        self.assertEqual((self.state.read_bytes(), config.read_bytes()), before)
        config.write_bytes('<!DOCTYPE settings [<!ENTITY root "wrong">]>'
                           '<string name="ROMDirectory" value="&root;" />'.encode('utf-16'))
        with self.assertRaises(DiscoveryError):
            preview(self.state)

    def test_powershell_literal_dollars_and_backticks_are_not_reexpanded(self):
        paths = parse_paths("$emulationPath='E:\\Games $cash `literal'\r\n"
                            '$romsPath="$emulationPath\\roms"\r\n', {})
        self.assertEqual(paths['romspath'], 'E:\\Games $cash `literal\\roms')
        for text in ('if ($false) {\n$romsPath="E:/Wrong"\n}',
                     '$romsPath="$emulationPath/roms"\n$emulationPath="E:/Later"',
                     '$unused="$(Set-Variable romsPath E:/Wrong)"'):
            with self.subTest(text=text), self.assertRaises(DiscoveryError):
                parse_paths(text, {})

    def test_manager_folder_override_does_not_relocate_prior_executable_defaults(self):
        appdata = self.root / 'Roaming'
        env = {'appdata': str(appdata), 'userprofile': str(self.root)}
        default_frontend = appdata / 'EmuDeck' / 'EmulationStation-DE'
        esde(default_frontend, self.library / 'roms')
        self.state.write_text(f"$emudeckFolder='{self.root / 'Other manager'}'\n",
                              encoding='utf-8')
        installation = preview(self.state, env=env)['installations'][0]
        self.assertEqual(installation['executable'], str(default_frontend / 'ES-DE.exe'))
        self.assertEqual(installation['emulators_root'], str(appdata / 'EmuDeck' / 'Emulators'))
        self.assertEqual(parse_paths('$romsPath="$emusPath/roms"', env)['romspath'],
                         str(appdata) + '/EmuDeck/Emulators/roms')

    def test_custom_exclusive_systems_and_resource_overrides_are_effective(self):
        config = self.frontend / 'ES-DE'
        custom = config / 'custom_systems' / 'es_systems.xml'
        custom.parent.mkdir()
        custom.write_text('<loadExclusive />' + FIXTURE['custom_systems'], encoding='utf-8')
        bundled = self.frontend / 'resources' / 'systems' / 'windows' / 'es_systems.xml'
        bundled.write_text('<broken', encoding='utf-8')
        self.assertEqual(preview(self.state)['installations'][0]['cores']['gba'][0]['core'],
                         'gpsp')
        custom.unlink()
        override = config / 'resources' / 'systems' / 'windows' / 'es_systems.xml'
        override.parent.mkdir(parents=True)
        override.write_text(FIXTURE['custom_systems'], encoding='utf-8')
        self.assertEqual(preview(self.state)['installations'][0]['cores']['gba'][0]['core'],
                         'gpsp')

    def test_retroarch_last_assignment_and_unsupported_config_fail_explicitly(self):
        cfg = self.emulators / 'RetroArch' / 'retroarch.cfg'
        cfg.write_text('savefile_directory = "../../old"\r\n'
                       'savefile_directory = "default"\r\n', encoding='utf-8')
        self.assertEqual(preview(self.state)['installations'][0]['retroarch']['roots'], {})
        for text in ('savefile_directory = unquoted', '#include "other.cfg"'):
            with self.subTest(text=text), self.assertRaises(DiscoveryError):
                cfg.write_text(text, encoding='utf-8')
                preview(self.state)

    def test_oversize_configuration_is_rejected_on_initial_and_final_read(self):
        snapshot = Snapshot()
        snapshot.read(self.state)
        self.state.write_bytes(b'#' * (4 * 1024 * 1024 + 1))
        with self.assertRaises(DiscoveryError):
            preview(self.state)
        with self.assertRaises(DiscoveryError):
            snapshot.revision()

    def test_windows_percent_and_unicode_storage_names_are_preserved(self):
        library = self.root / 'Games 100% - %FOLDER% - \u65e5\u672c\u8a9e'
        managed(self.root, library)
        installation = preview(self.state)['installations'][0]
        self.assertEqual(installation['roots']['roms'], str(library / 'roms'))

    def test_espath_substitution_does_not_reexpand_tildes_in_the_executable_path(self):
        frontend = self.root / '~Frontend %CUSTOM%'
        esde(frontend, self.library / 'roms')
        config = frontend / 'ES-DE' / 'settings' / 'es_settings.xml'
        config.write_text('<string name="ROMDirectory" value="%ESPATH%/Games" />',
                          encoding='utf-8')
        installation = resolve_esde(frontend, Snapshot())
        self.assertEqual(installation['roots']['roms'], str(frontend / 'Games'))
        self.assertEqual(installation['roots']['media'], str(frontend / 'ES-DE' / 'downloaded_media'))


if __name__ == '__main__':
    unittest.main()
