"""Evidence fixtures, not emulator execution or a Windows support declaration."""
from dataclasses import replace
import gzip
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from link_support import make_link  # noqa: E402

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
                member='Game.nds', members=None, writing=lambda: False,
                owned_state_paths=None, **changes):
        content = self.root / 'roms' / member
        content.parent.mkdir(parents=True, exist_ok=True)
        if not content.exists():
            content.write_bytes(b'fixture content')
        identity = SaveIdentity(12, member, self.profile.id, emulator,
                                '0.9.13' if emulator == 'desmume' else '0.11.2',
                                emulator, 'exact-fixture-build', kind, slot,
                                format or ('desmume-state' if emulator == 'desmume' else 'jgenesis-jst'),
                                'windows')
        return R.artifact_adapter(self.profile, system, emulator, None,
                                  replace(identity, **changes), executable=self.exe,
                                  effective_config=self.config, working_dir=self.exe.parent,
                                  owned_members=members or (member,), writing=writing,
                                  owned_state_paths=owned_state_paths)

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
                        if emulator not in ('desmume', 'jgenesis') and not (
                                emulator in ('hatari', 'gopher64') and kind == 'state'):
                            self.assertEqual(capability.state, 'unknown')
                            identity = SaveIdentity(1, 'Game.zip', self.profile.id, emulator,
                                                    'unknown', core or emulator, 'unknown',
                                                    kind, '0', 'container', 'windows')
                            with self.assertRaisesRegex(NotImplementedError, capability.reason):
                                R.artifact_adapter(self.profile, system, emulator, core, identity,
                                                   executable=self.exe, effective_config=self.config,
                                                   working_dir=self.exe.parent,
                                                   owned_members=('Game.zip',), writing=lambda: False)
                        elif emulator == 'hatari':
                            self.assertEqual(capability.state, 'available')
                            self.config.write_text('[Memory]\nszMemoryCaptureFileName=Game.sav\n'
                                                   'szAutoSaveFileName=Game.auto.sav\n')
                            with self.assertRaisesRegex(ValueError, 'ownership'):
                                self.adapter('atarist', 'hatari', member='Game.st', slot='manual',
                                             format='hatari-snapshot', runtime_version='2.5.0')
                        elif emulator == 'gopher64':
                            self.assertEqual(capability.state, 'available')
                            self.config.write_text('{}')
                            with self.assertRaisesRegex(NotImplementedError, 'nonportable'):
                                self.adapter('n64', 'gopher64', member='Game.z64', slot='0',
                                             format='gopher64-state', runtime_version='1.1.42')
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

    def test_jgenesis_every_accepted_extension_path_mode_and_slot(self):
        for mode in ('EmulatorFolder', 'RomFolder', 'Custom'):
            self.config.write_text(
                f'[common]\nstate_path="{mode}"\nsave_path="{mode}"\n'
                'custom_state_path="../../override"\ncustom_save_path="../../override"\n')
            for system, extensions in R._JGENESIS_EXTENSIONS.items():
                for extension in extensions:
                    namespace = 'scd' if system == 'megacd' else extension
                    directory = {
                        'EmulatorFolder': self.exe.parent / 'states' / namespace,
                        'RomFolder': self.root / 'roms' / system,
                        'Custom': self.root / 'override' / namespace,
                    }[mode]
                    for slot in range(10):
                        with self.subTest(mode=mode, system=system, extension=extension, slot=slot):
                            adapter = self.adapter(system, 'jgenesis',
                                                   member=f'{system}/Game.v1.{extension.upper()}',
                                                   slot=str(slot))
                            self.assertEqual(adapter.path, directory / f'Game.v1_{slot}.jst')
                    if system in R._SINGLE_SAVE_SYSTEMS:
                        save = self.adapter(system, 'jgenesis',
                                            member=f'{system}/Game.v1.{extension}',
                                            kind='save', slot='battery', format='jgenesis-sav')
                        save_directory = (self.exe.parent / 'saves' / namespace
                                          if mode == 'EmulatorFolder' else directory)
                        self.assertEqual(save.path, save_directory / 'Game.v1.sav')

    def test_retargeted_parents_and_changed_runtime_refuse_without_touching_shared_data(self):
        self.config.write_text('[PathSettings]\nStateSlots=states\n')
        adapter = self.adapter('nds', 'desmume')
        adapter.path.parent.mkdir()
        adapter.path.write_bytes(b'original')
        pack = self.root / 'artifact.zip'
        adapter.pack(pack)
        shared = self.root / 'shared'
        shared.mkdir()
        sentinel = shared / adapter.path.name
        sentinel.write_bytes(b'unrelated shared state')
        retired = adapter.path.parent.with_name('retired')
        adapter.path.parent.rename(retired)
        make_link(self, adapter.path.parent, shared, directory=True)
        for operation in (adapter.discover, lambda: adapter.pack(pack), lambda: adapter.restore(pack)):
            with self.assertRaisesRegex(ValueError, 'Linked'):
                operation()
            self.assertEqual(sentinel.read_bytes(), b'unrelated shared state')
        adapter.path.parent.unlink()
        retired.rename(adapter.path.parent)
        self.config.write_text('[PathSettings]\nStateSlots=shared\n')
        with self.assertRaisesRegex(ValueError, 'changed'):
            adapter.restore(pack)
        self.assertEqual(sentinel.read_bytes(), b'unrelated shared state')

    def test_linked_launch_content_and_emulator_unsupported_ini_inheritance_refuse(self):
        self.config.write_text('[PathSettings]\nStateSlots=states\n')
        content = self.root / 'roms' / 'Game.nds'
        content.parent.mkdir()
        other = content.with_name('Other.nds')
        other.write_bytes(b'other game')
        make_link(self, content, other)
        with self.assertRaisesRegex(ValueError, 'Linked'):
            self.adapter('nds', 'desmume')
        content.unlink()
        self.config.write_text('[DEFAULT]\nStateSlots=states\n[PathSettings]\n')
        with self.assertRaisesRegex(ValueError, 'DEFAULT'):
            self.adapter('nds', 'desmume')
        self.config.write_text('[PathSettings]\nStateSlots=states\n', encoding='utf-16')
        self.assertEqual(self.adapter('nds', 'desmume').path,
                         self.exe.parent / 'states' / 'Game.ds9')

    def test_hatari_configured_manual_and_auto_snapshots_preserve_opaque_bytes(self):
        paths = {('Game.st', 'manual'): self.root / 'snapshots' / 'Game.sav',
                 ('Game.st', 'auto'): self.root / 'snapshots' / 'Game.auto.sav'}
        self.config.write_text('[Memory]\nbAutoSave=TRUE\n'
                               'szMemoryCaptureFileName=../../snapshots/Game.sav\n'
                               f'szAutoSaveFileName={paths["Game.st", "auto"]}\n')
        for slot, payload in (('manual', b'2.5.0\0\1opaque fixture'),
                              ('auto', gzip.compress(b'2.5.0\0\1opaque fixture'))):
            adapter = self.adapter('atarist', 'hatari', member='Game.st', slot=slot,
                                   format='hatari-snapshot', runtime_version='2.5.0',
                                   owned_state_paths=paths)
            self.assertEqual(adapter.path, paths['Game.st', slot])
            adapter.path.parent.mkdir(exist_ok=True)
            unrelated = adapter.path.parent / 'Other.sav'
            unrelated.write_bytes(b'keep unrelated title')
            adapter.path.write_bytes(payload)
            pack = self.root / f'{slot}.zip'
            adapter.pack(pack)
            adapter.path.write_bytes(b'local progress')
            adapter.restore(pack)
            self.assertEqual(adapter.path.read_bytes(), payload)
            self.assertEqual(unrelated.read_bytes(), b'keep unrelated title')
            self.assertEqual(next(adapter.path.parent.glob(adapter.path.name + '.backup-*')).read_bytes(),
                             b'local progress')

    def test_hatari_missing_disabled_global_or_colliding_snapshots_refuse(self):
        self.config.write_text('[Memory]\nbAutoSave=FALSE\n'
                               'szMemoryCaptureFileName=Game.sav\nszAutoSaveFileName=Game.auto.sav\n')
        paths = {('Game.st', 'manual'): self.exe.parent / 'Game.sav',
                 ('Game.st', 'auto'): self.exe.parent / 'Game.auto.sav'}

        def select(**changes):
            return self.adapter('atarist', 'hatari', member='Game.st',
                                format='hatari-snapshot', runtime_version='2.5.0',
                                owned_state_paths=paths, **changes)

        with self.assertRaisesRegex(NotImplementedError, 'disabled'):
            select(slot='auto')
        with self.assertRaisesRegex(ValueError, 'numbered'):
            select(slot='0')
        paths['Other.st', 'manual'] = paths['Game.st', 'manual']
        paths['Other.st', 'auto'] = self.exe.parent / 'Other.auto.sav'
        with self.assertRaisesRegex(ValueError, 'collides'):
            select(slot='manual', members=('Game.st', 'Other.st'))
        del paths['Other.st', 'manual']
        del paths['Other.st', 'auto']
        paths['Game.st', 'manual'] = self.exe.parent / 'hatari.sav'
        with self.assertRaisesRegex(ValueError, 'differs'):
            select(slot='manual')
        self.config.write_text('[Memory]\nszMemoryCaptureFileName=hatari.sav\n'
                               'szAutoSaveFileName=Game.auto.sav\n')
        with self.assertRaisesRegex(ValueError, 'Global'):
            select(slot='manual')
        self.config.write_text('[Memory]\nszMemoryCaptureFileName=\nszAutoSaveFileName=\n')
        with self.assertRaises(ValueError):
            select(slot='manual')
        self.config.write_text('[Memory]\nszMemoryCaptureFileName=shared.img\n'
                               'szAutoSaveFileName=Game.auto.sav\n')
        with self.assertRaisesRegex(ValueError, 'disk or directory'):
            select(slot='manual')

    def test_runtime_change_during_selection_is_rejected(self):
        self.config.write_text('[PathSettings]\nStateSlots=states\n')
        original = R._ini

        def changed(path, data):
            parsed = original(path, data)
            path.write_text('[PathSettings]\nStateSlots=shared\n')
            return parsed

        with patch.object(R, '_ini', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'changed'):
                self.adapter('nds', 'desmume')

    def gopher_fixture(self, title=b'GAME: TITLE!', game_id=b'NGM'):
        marker = self.exe.parent / 'portable.txt'
        marker.touch()
        self.config = self.exe.parent / 'portable_data' / 'config' / 'config.json'
        self.config.parent.mkdir(parents=True, exist_ok=True)
        self.config.write_text('{}')
        rom = bytearray(0x1000)
        rom[:4] = b'\x80\x37\x12\x40'
        rom[0x20:0x34] = title.ljust(20, b'\0')
        rom[0x3B:0x3E] = game_id
        content = self.root / 'roms' / 'Game.z64'
        content.parent.mkdir(exist_ok=True)
        content.write_bytes(rom)
        return marker, content, bytes(rom)

    def test_gopher64_portable_header_hash_slots_and_exact_state_roundtrip(self):
        marker, content, rom = self.gopher_fixture()
        for slot in range(10):
            adapter = self.adapter('n64', 'gopher64', member='Game.z64', slot=str(slot),
                                   format='gopher64-state', runtime_version='1.1.42')
            expected = (self.exe.parent / 'portable_data' / 'data' / 'states'
                        / f'GAME TITLE-{hashlib.sha256(rom).hexdigest().upper()}.state{slot}')
            self.assertEqual(adapter.path, expected)
        adapter.path.parent.mkdir(parents=True)
        adapter.path.write_bytes(b'opaque native ZIP/Zstd state fixture')
        unrelated = adapter.path.parent / 'Other.state9'
        unrelated.write_bytes(b'keep')
        pack = self.root / 'gopher-state.zip'
        adapter.pack(pack)
        adapter.path.write_bytes(b'local progress')
        adapter.restore(pack)
        self.assertEqual(adapter.path.read_bytes(), b'opaque native ZIP/Zstd state fixture')
        self.assertEqual(unrelated.read_bytes(), b'keep')
        marker.unlink()
        with self.assertRaises(FileNotFoundError):
            adapter.restore(pack)
        self.assertEqual(unrelated.read_bytes(), b'keep')

    def test_gopher64_duplicate_roms_invalid_headers_and_fallback_names(self):
        marker, content, rom = self.gopher_fixture(title=b'\xff' * 20)
        self.assertTrue(R._gopher64_stem(content).startswith('NGM-'))
        other = content.with_name('Other.z64')
        other.write_bytes(rom)
        with self.assertRaisesRegex(ValueError, 'collides'):
            self.adapter('n64', 'gopher64', member='Game.z64', slot='0',
                         format='gopher64-state', runtime_version='1.1.42',
                         members=('Game.z64', 'Other.z64'))
        with self.assertRaisesRegex(NotImplementedError, 'Z64'):
            self.adapter('n64', 'gopher64', member='Game.v64', slot='0',
                         format='gopher64-state', runtime_version='1.1.42')
        broken = bytearray(rom)
        broken[:4] = b'\x37\x80\x40\x12'
        content.write_bytes(broken)
        with self.assertRaisesRegex(NotImplementedError, 'byte order'):
            self.adapter('n64', 'gopher64', member='Game.z64', slot='0',
                         format='gopher64-state', runtime_version='1.1.42')
        content.write_bytes(b'not a ROM')
        with self.assertRaises(NotImplementedError):
            self.adapter('n64', 'gopher64', member='Game.z64', slot='0',
                         format='gopher64-state', runtime_version='1.1.42')
        _, content, _ = self.gopher_fixture(title=b'\0' * 20, game_id=b'\0\0\0')
        self.assertTrue(R._gopher64_stem(content).startswith('UNK-'))

    def test_gopher64_invalid_config_version_and_rom_changed_during_hash_refuse(self):
        _, content, rom = self.gopher_fixture()
        with self.assertRaisesRegex(NotImplementedError, '1.1.42'):
            self.adapter('n64', 'gopher64', member='Game.z64', slot='0',
                         format='gopher64-state', runtime_version='future')
        self.config.write_text('[]')
        with self.assertRaisesRegex(ValueError, 'JSON object'):
            self.adapter('n64', 'gopher64', member='Game.z64', slot='0',
                         format='gopher64-state', runtime_version='1.1.42')
        self.config.write_text('{}')
        original = R._gopher64_stem

        def changed(path):
            stem = original(path)
            path.write_bytes(rom + b'changed')
            return stem

        with patch.object(R, '_gopher64_stem', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'changed'):
                self.adapter('n64', 'gopher64', member='Game.z64', slot='0',
                             format='gopher64-state', runtime_version='1.1.42')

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
