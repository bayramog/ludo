"""Evidence fixtures, not emulator execution or a Windows support declaration."""
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine.installations import InstallationProfile
from romm_sync_engine.retrobat_inventory import parse_manifest
from romm_sync_engine import retrobat_saves as R
from romm_sync_engine.save_adapters import SaveIdentity


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.profile = InstallationProfile(
            'retrobat-a', 'Fixture', 'retrobat', 'retrobat', 'standalone',
            str(self.root), *(str(self.root / name) for name in ('roms', 'saves', 'states', 'metadata')))
        self.exe = self.root / 'emulators' / 'runtime' / 'runtime.exe'
        self.exe.parent.mkdir(parents=True)
        self.exe.write_bytes(b'fixture only, not an executable')
        self.config = self.exe.parent / 'effective.cfg'

    def adapter(self, system, emulator, *, kind='state', slot='9', format=None,
                member='Game.nds', members=None, writing=lambda: False, **changes):
        content = self.root / 'roms' / member
        content.parent.mkdir(parents=True, exist_ok=True)
        content.write_bytes(b'fixture content')
        identity = SaveIdentity(12, member, self.profile.id, emulator,
                                '0.9.13' if emulator == 'desmume' else '0.11.2',
                                emulator, 'exact-fixture-build', kind, slot,
                                format or ('desmume-state' if emulator == 'desmume' else 'jgenesis-jst'),
                                'windows')
        return R.artifact_adapter(self.profile, system, emulator, None,
                                  replace(identity, **changes), executable=self.exe,
                                  effective_config=self.config, working_dir=self.exe.parent,
                                  owned_members=members or (member,), writing=writing)

    def test_every_brief_variant_matches_pinned_manifest_and_refuses_unknowns(self):
        source = Path(__file__).resolve().parents[2] / 'docs/windows/sources/es_systems-8.3.1.cfg'
        manifest = parse_manifest(source.read_bytes(), require_pin=True)
        actual = {(s['system'], v['emulator'], v['core'])
                  for s in manifest for v in s['variants']}
        for emulator, variants in R.VARIANTS.items():
            expected = {(system, core) for system, runtime, core in actual if runtime == emulator}
            self.assertEqual(set(variants), expected, emulator)
            for system, core in variants:
                for kind in ('save', 'state'):
                    with self.subTest(emulator=emulator, system=system, core=core, kind=kind):
                        capability = R.artifact_capability(system, emulator, core, kind)
                        if emulator not in ('desmume', 'jgenesis'):
                            self.assertEqual(capability.state, 'unknown')
                            identity = SaveIdentity(1, 'Game.zip', self.profile.id, emulator,
                                                    'unknown', core or emulator, 'unknown',
                                                    kind, '0', 'container', 'windows')
                            with self.assertRaisesRegex(NotImplementedError, capability.reason):
                                R.artifact_adapter(self.profile, system, emulator, core, identity,
                                                   executable=self.exe, effective_config=self.config,
                                                   working_dir=self.exe.parent,
                                                   owned_members=('Game.zip',), writing=lambda: False)
        with self.assertRaises(ValueError):
            R.artifact_capability('dos', 'libretro', 'dosbox_pure', 'state')

    def test_desmume_effective_absolute_and_module_relative_paths_and_all_slots(self):
        self.config.write_text('[PathSettings]\nBattery=..\\battery\nStateSlots=.\\StateSlots\n',
                               encoding='utf-8-sig')
        battery = self.adapter('nds', 'desmume', kind='save', slot='battery', format='desmume-dsv')
        self.assertEqual(battery.path, self.exe.parent.parent / 'battery' / 'Game.dsv')
        for slot in range(10):
            adapter = self.adapter('nds', 'desmume', slot=str(slot))
            self.assertEqual(adapter.path, self.exe.parent / 'StateSlots' / f'Game.ds{slot}')
        self.config.write_text(f'[PathSettings]\nStateSlots={self.root}/override\n')
        self.assertEqual(self.adapter('nds', 'desmume').path, self.root / 'override' / 'Game.ds9')

    def test_jgenesis_all_variants_and_namespace_overrides(self):
        extensions = {'gamegear': 'gg', 'gb': 'gb', 'gba': 'gba', 'gbc': 'gbc',
                      'mastersystem': 'sms', 'megacd': 'cue', 'megadrive': 'md',
                      'nes': 'nes', 'sega32x': '32x', 'snes': 'sfc'}
        self.config.write_text('[common]\nstate_path="EmulatorFolder"\nsave_path="EmulatorFolder"\n')
        for system, extension in extensions.items():
            with self.subTest(system=system):
                namespace = 'scd' if system == 'megacd' else extension
                for slot in range(10):
                    adapter = self.adapter(system, 'jgenesis', member=f'Game.{extension}', slot=str(slot))
                    self.assertEqual(adapter.path, self.exe.parent / 'states' / namespace / f'Game_{slot}.jst')
                adapter.path.parent.mkdir(parents=True, exist_ok=True)
                adapter.path.write_bytes(b'opaque native JSTATE fixture')
                pack = self.root / f'{system}-state.zip'
                adapter.pack(pack)
                adapter.path.write_bytes(b'local progress')
                adapter.restore(pack)
                self.assertEqual(adapter.path.read_bytes(), b'opaque native JSTATE fixture')
                if system in {'gamegear', 'mastersystem', 'megadrive', 'nes', 'sega32x'}:
                    save = self.adapter(system, 'jgenesis', member=f'Game.{extension}',
                                        kind='save', slot='battery', format='jgenesis-sav')
                    self.assertEqual(save.path, self.exe.parent / 'saves' / namespace / 'Game.sav')
                    save.path.parent.mkdir(parents=True, exist_ok=True)
                    save.path.write_bytes(b'battery fixture')
                    pack = self.root / f'{system}-save.zip'
                    save.pack(pack)
                    save.path.write_bytes(b'changed')
                    save.restore(pack)
                    self.assertEqual(save.path.read_bytes(), b'battery fixture')
                else:
                    with self.assertRaises(NotImplementedError):
                        self.adapter(system, 'jgenesis', member=f'Game.{extension}', kind='save')
        for mode in ('Custom', 'RomFolder'):
            self.config.write_text(f'[common]\nstate_path="{mode}"\ncustom_state_path="../../override"\n')
            adapter = self.adapter('nes', 'jgenesis', member='folder/Game.nes', slot='0')
            expected = (self.root / 'override' / 'nes' if mode == 'Custom'
                        else self.root / 'roms' / 'folder')
            self.assertEqual(adapter.path, expected / 'Game_0.jst')

    def test_custom_paths_use_runtime_cwd_and_bad_roots_refuse(self):
        cwd = self.root / 'runtime-cwd'
        cwd.mkdir()
        self.config.write_text('[common]\nstate_path="Custom"\ncustom_state_path="states"\n')
        adapter = self.adapter('nes', 'jgenesis', member='Game.nes')
        selected = R.artifact_adapter(self.profile, 'nes', 'jgenesis', None, adapter.identity,
                                      executable=self.exe, effective_config=self.config,
                                      working_dir=cwd, owned_members=('Game.nes',),
                                      writing=lambda: False)
        self.assertEqual(selected.path, cwd / 'states/nes/Game_9.jst')
        self.config.write_text('[common]\nstate_path="UnknownMode"\n')
        with self.assertRaises(NotImplementedError):
            self.adapter('nes', 'jgenesis', member='Game.nes')
        blocked = self.root / 'not-a-directory'
        blocked.write_bytes(b'file')
        self.config.write_text(f'[PathSettings]\nStateSlots={blocked}\n')
        with self.assertRaisesRegex(ValueError, 'not a directory'):
            self.adapter('nds', 'desmume')

    def test_missing_config_bad_versions_slots_formats_and_archives_refuse(self):
        self.config.write_text('[PathSettings]\nStateSlots=states\n')
        for changes in ({'slot': '10'}, {'slot': '-1'}, {'slot': '09'},
                        {'format': 'memory-card'}, {'installation_id': 'other'},
                        {'runtime': 'retroarch'}, {'os': 'linux'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.adapter('nds', 'desmume', **changes)
        with self.assertRaises(NotImplementedError):
            self.adapter('nds', 'desmume', runtime_version='future')
        with self.assertRaises(NotImplementedError):
            self.adapter('nds', 'desmume', member='Game.zip')
        self.config.write_text('[PathSettings]\n')
        with self.assertRaises(R.configparser.NoOptionError):
            self.adapter('nds', 'desmume')
        self.config.write_text('[PathSettings]\nStateSlots=C:relative\n')
        with self.assertRaises(ValueError):
            self.adapter('nds', 'desmume')

    def test_collisions_refuse_and_rom_folder_only_checks_its_own_directory(self):
        self.config.write_text('[PathSettings]\nStateSlots=states\n')
        with self.assertRaisesRegex(ValueError, 'collides'):
            self.adapter('nds', 'desmume', members=('Game.nds', 'other/game.nds'))
        self.config.write_text('[common]\nstate_path="RomFolder"\n')
        adapter = self.adapter('nes', 'jgenesis', member='a/Game.nes',
                               members=('a/Game.nes', 'b/Game.nes'))
        self.assertEqual(adapter.path, self.root / 'roms/a/Game_9.jst')
        with self.assertRaisesRegex(ValueError, 'collides'):
            self.adapter('nes', 'jgenesis', member='a/Game.nes',
                         members=('a/Game.nes', 'a/game.nes'))

    def test_existing_file_adapter_preserves_bytes_backups_and_refuses_active_writer(self):
        self.config.write_text('[PathSettings]\nStateSlots=states\n')
        adapter = self.adapter('nds', 'desmume')
        adapter.path.parent.mkdir()
        payload = b'opaque native compressed bytes'
        adapter.path.write_bytes(payload)
        unrelated = adapter.path.parent / 'Other.ds9'
        unrelated.write_bytes(b'keep')
        pack = self.root / 'artifact.zip'
        adapter.pack(pack)
        adapter.path.write_bytes(b'new local progress')
        adapter.restore(pack)
        self.assertEqual(adapter.path.read_bytes(), payload)
        self.assertEqual(unrelated.read_bytes(), b'keep')
        self.assertEqual(next(adapter.path.parent.glob('*.backup-*')).read_bytes(), b'new local progress')
        active = self.adapter('nds', 'desmume', writing=lambda: True)
        with self.assertRaises(RuntimeError):
            active.restore(pack)
        with patch('romm_sync_engine.save_adapters.shutil.copy2', side_effect=OSError('backup failed')):
            with self.assertRaisesRegex(OSError, 'backup failed'):
                adapter.restore(pack)
        self.assertEqual(adapter.path.read_bytes(), payload)
        foreign = replace(adapter.identity, runtime_version='future')
        with self.assertRaisesRegex(ValueError, 'runtime_version'):
            adapter.compatibility(replace(adapter.read(pack), identity=foreign))


if __name__ == '__main__':
    unittest.main()
