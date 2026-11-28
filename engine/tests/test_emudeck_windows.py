"""Read-only Windows manager/portable ES-DE fixtures, runnable without pytest."""

import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine.emudeck import default_settings_path, parse_paths, preview
from romm_sync_engine.frontend_installations import DiscoveryError, Snapshot, resolve_esde
from emudeck_fixture import FIXTURE, esde, managed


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
        # No cache remains after a caller mutates its own result.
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
        legacy_settings = self.frontend / '.emulationstation' / 'settings' / 'es_settings.xml'
        legacy_settings.unlink()
        settings = self.frontend / 'ES-DE' / 'settings' / 'es_settings.xml'
        for data in (b'<broken', b'<!DOCTYPE config [<!ENTITY x "y">]><config/>'):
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
        # Windows symlink privilege is not assumed by CI; junctions need live evidence.
        try:
            (config / 'gamelists').symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest('host cannot create directory symlinks')
        self.assertEqual(preview(self.state)['installations'][0]['gamelists_root'], str(target))

    def test_windows_percent_and_unicode_storage_names_are_preserved(self):
        library = self.root / 'Games 100% - \u65e5\u672c\u8a9e'
        managed(self.root, library)
        installation = preview(self.state)['installations'][0]
        self.assertEqual(installation['roots']['roms'], str(library / 'roms'))


if __name__ == '__main__':
    unittest.main()
