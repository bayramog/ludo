"""Portable adapter and restore failure evidence; no emulator or RomM required."""
import io
import json
from dataclasses import replace
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import emulator_saves, folder_saves, save_adapters as A, retrobat_saves
from romm_sync_engine.retrobat import RetroBatInstallation
from romm_sync_engine.retrobat_launcher import LaunchContext
from romm_sync_engine.save_channels import rom_file_for_save
from romm_sync_engine import sync_core
from romm_sync_engine.sync_core import AutoSyncManager, RetroArchInterface, SaveFileHandler


def identity(**changes):
    base = A.SaveIdentity(12, 'Game (USA)/Disc 1.cue', 'retrobat-a',
                          'retroarch', '1.20.0', 'snes9x', '1.63',
                          'state', '10', 'libretro-state', 'windows')
    return replace(base, **changes)


def archive(files):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as z:
        for name, data in files.items():
            z.writestr(name, data)
    stream.seek(0)
    return zipfile.ZipFile(stream)


class RetroBatEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.emulators = self.root / 'emulators'
        self.emulator = self.emulators / 'snes9x'
        self.emulator.mkdir(parents=True)
        (self.root / 'Game (USA).sfc').write_bytes(b'fixture content')
        self.local = self.root / 'emulationstation'
        self.local.mkdir()
        (self.local / 'emulatorLauncher.cfg').write_text('snes9x=snes9x\n')
        self.installation = RetroBatInstallation(
            'retrobat-a', str(self.root), '8.3.1', '', '',
            {'emulators': str(self.emulators), 'saves': str(self.root / 'saves')})

    def context(self, emulator='snes9x', system='snes', core=''):
        return LaunchContext(system, emulator, core,
                             str(self.root / 'Game (USA).sfc'), '', '', ())

    def config(self, save='../../saves/snes', state='../../saves/snes/snes9x/sstates'):
        (self.emulator / 'snes9x.conf').write_text(
            '[Settings\\Win\\Files]\r\n'
            f'Dir:SRAM = "{save}"\r\nDir:Savestates = "{state}"\r\n',
            encoding='utf-8')

    def adapter(self, context=None, kind='state', slot='0', **kwargs):
        context = context or self.context()
        ident = identity(member='Game (USA).sfc', runtime='snes9x',
                         runtime_version='1.63', core_version='1.63',
                         kind=kind, slot=slot,
                         format='snes9x-state' if kind == 'state' else 'snes9x-sram')
        return retrobat_saves.file_adapter(
            self.installation, context, ident, kwargs.pop('writing', lambda: False),
            exclusive=kwargs.pop('exclusive', True), **kwargs)

    def test_every_manifest_variant_has_an_explicit_gate_and_unknown_cannot_write(self):
        import xml.etree.ElementTree as ET
        manifest = Path(__file__).resolve().parents[2] / 'docs/windows/sources/es_systems-8.3.1.cfg'
        systems = ET.parse(manifest).getroot()
        sentinel = self.root / 'shared-card'
        sentinel.write_bytes(b'unrelated game')
        for emulator, variants in retrobat_saves.VARIANTS.items():
            actual = set()
            for system in systems.findall('system'):
                for runtime in system.findall('emulators/emulator'):
                    if runtime.get('name') == emulator:
                        cores = runtime.findall('cores/core')
                        actual.update((system.findtext('name'), core.text or '') for core in cores)
                        if not cores:
                            actual.add((system.findtext('name'), ''))
            self.assertEqual(set(variants), actual, emulator)
            for system, core in variants:
                for kind in ('save', 'state'):
                    with self.subTest(emulator=emulator, system=system, core=core, kind=kind):
                        context = self.context(emulator, system, core)
                        gate = retrobat_saves.capability(context, kind)
                        if (emulator in ('snes9x', 'stella', 'supermodel')
                                or emulator == 'raine' and kind == 'state'):
                            self.assertEqual(gate.evidence, 'automated')
                            continue
                        self.assertEqual(gate.state, 'unknown')
                        ident = identity(runtime=emulator, core=core or emulator, kind=kind)
                        with self.assertRaisesRegex(NotImplementedError, gate.reason):
                            retrobat_saves.file_adapter(
                                self.installation, context, ident, lambda: False, exclusive=True)
                        self.assertEqual(sentinel.read_bytes(), b'unrelated game')
        with self.assertRaises(ValueError):
            retrobat_saves.capability(self.context('ppsspp', 'snes'), 'save')

    def test_both_snes_variants_preserve_all_slots_and_sram_and_other_game(self):
        for system in ('snes', 'snes-msu1'):
            self.config(f'../../saves/{system}', f'../../saves/{system}/snes9x/sstates')
            for kind, slots in (('save', ('battery',)), ('state', map(str, range(100)))):
                for slot in slots:
                    with self.subTest(system=system, kind=kind, slot=slot):
                        adapter = self.adapter(self.context(system=system), kind, slot)
                        expected = '.srm' if kind == 'save' else f'.{int(slot):03d}'
                        self.assertEqual(adapter.path.name, 'Game (USA)' + expected)
                        adapter.path.parent.mkdir(parents=True, exist_ok=True)
                        adapter.path.write_bytes(b'\x1f\x8bopaque compressed or raw payload')
                        other = adapter.path.parent / ('Other' + expected)
                        other.write_bytes(b'unrelated')
                        pack = self.root / 'artifact.zip'
                        adapter.pack(pack)
                        adapter.path.write_bytes(b'local progress')
                        adapter.restore(pack)
                        self.assertEqual(adapter.path.read_bytes(), b'\x1f\x8bopaque compressed or raw payload')
                        self.assertEqual(other.read_bytes(), b'unrelated')
                        self.assertTrue(any(p.read_bytes() == b'local progress'
                                            for p in adapter.path.parent.glob('*.backup-*')))

    def test_effective_overrides_win_and_missing_or_empty_config_has_no_fallback(self):
        override = self.root / 'override'
        self.config(str(override), str(override / 'states'))
        self.assertEqual(self.adapter(kind='save', slot='battery').path.parent, override)
        self.assertEqual(self.adapter().path.parent, override / 'states')
        self.config(state='')
        with self.assertRaisesRegex(NotImplementedError, 'Empty'):
            self.adapter()
        (self.emulator / 'snes9x.conf').write_text('[Settings]\nUnrelated=1\n')
        with self.assertRaisesRegex(NotImplementedError, 'unknown'):
            self.adapter()
        (self.emulator / 'snes9x.conf').unlink()
        with self.assertRaises(FileNotFoundError):
            self.adapter()

    def test_invalid_identity_slots_and_shared_ownership_are_refused(self):
        self.config()
        for slot in ('100', '-1', 'auto', '00', '../escape'):
            with self.subTest(slot=slot), self.assertRaises(ValueError):
                self.adapter(slot=slot)
        with self.assertRaisesRegex(ValueError, 'ownership'):
            self.adapter(exclusive=False)
        for field, value in (('installation_id', 'other'), ('runtime', 'retroarch'),
                             ('core', 'other'), ('os', 'linux'),
                             ('runtime_version', 'unknown'), ('member', 'Other.sfc')):
            ident = identity(member='Game (USA).sfc', runtime='snes9x',
                             runtime_version='1.63', core_version='1.63',
                             format='snes9x-state', slot='0')
            with self.subTest(field=field), self.assertRaises(ValueError):
                retrobat_saves.file_adapter(self.installation, self.context(),
                                            replace(ident, **{field: value}), lambda: False,
                                            exclusive=True)
        self.installation = replace(self.installation, version='8.4')
        with self.assertRaisesRegex(NotImplementedError, '8.3.1'):
            self.adapter()

    def test_writer_and_failed_restore_preserve_snes_payload_and_versions(self):
        self.config()
        adapter = self.adapter()
        adapter.path.parent.mkdir(parents=True)
        adapter.path.write_bytes(b'old')
        pack = self.root / 'artifact.zip'
        adapter.pack(pack)
        adapter.path.write_bytes(b'local')
        with self.assertRaises(RuntimeError):
            self.adapter(writing=lambda: True).restore(pack)
        with patch.object(A.os, 'replace', side_effect=OSError('failed write')):
            with self.assertRaisesRegex(OSError, 'failed write'):
                adapter.restore(pack)
        self.assertEqual(adapter.path.read_bytes(), b'local')
        for field, value in (('runtime_version', '1.64'), ('core_version', '1.64'), ('os', 'linux')):
            target = A.FileSaveAdapter(replace(adapter.identity, **{field: value}),
                                       adapter.path, lambda: False, exclusive=True)
            with self.subTest(field=field), self.assertRaises(ValueError):
                target.restore(pack)

    def test_snes_native_config_comments_case_duplicates_and_continuations(self):
        (self.emulator / 'snes9x.conf').write_text(
            '[Settings\\Win\\Files]\n'
            'dir:Savestates=wrong-case\n'
            'Dir:Savestates=obsolete\n'
            'Dir:Savestates = "../../saves/##named" # native comment\n'
            'Dir:SRAM = ../../saves/\\\n'
            '  battery\n')
        self.assertEqual(self.adapter().path.parent, self.root / 'saves/#named')
        self.assertEqual(self.adapter(kind='save', slot='battery').path.parent,
                         self.root / 'saves/battery')
        (self.emulator / 'snes9x.conf').write_text(
            '[Settings\\Win\\Files]\ndir:Savestates=wrong-case\n')
        with self.assertRaisesRegex(NotImplementedError, 'unknown'):
            self.adapter()
        (self.emulator / 'snes9x.conf').write_text(
            '\ufeff[Settings\\Win\\Files]\nDir:Savestates=would-be-ignored-header\n')
        with self.assertRaisesRegex(NotImplementedError, 'BOM-prefixed'):
            self.adapter()

    def test_launcher_folder_override_and_retargeted_parent_cannot_overwrite_shared_storage(self):
        original = self.emulator
        self.emulator = self.root / 'custom-snes9x'
        self.emulator.mkdir()
        (self.local / 'emulatorLauncher.cfg').write_text(f'snes9x={self.emulator}\n')
        self.config(state='../owned')
        (original / 'snes9x.conf').write_text('[Settings\\Win\\Files]\nDir:Savestates=wrong\n')
        adapter = self.adapter()
        self.assertEqual(adapter.path.parent, self.root / 'owned')
        adapter.path.parent.mkdir()
        adapter.path.write_bytes(b'owned')
        pack = self.root / 'artifact.zip'
        adapter.pack(pack)
        adapter.path.unlink()
        adapter.path.parent.rmdir()
        adapter.path.parent.mkdir()
        unrelated = adapter.path
        unrelated.write_bytes(b'unrelated')
        # Model a retargeted directory/reparse point without symlink privileges.
        with patch.object(retrobat_saves, '_is_link',
                          side_effect=lambda path: path == adapter.path.parent or A._is_link(path)):
            for operation in (adapter.discover, lambda: adapter.pack(pack),
                              lambda: adapter.restore(pack), self.adapter):
                with self.assertRaisesRegex(ValueError, 'Linked storage'):
                    operation()
        self.assertEqual(unrelated.read_bytes(), b'unrelated')

    def native_adapter(self, emulator, system, version, kind, slot, format, native_name=None,
                       *, writing=lambda: False, exclusive=True, **changes):
        context = self.context(emulator, system)
        ident = identity(member='Game (USA).sfc', runtime=emulator, core=emulator,
                         runtime_version=version, core_version=version,
                         kind=kind, slot=slot, format=format)
        return retrobat_saves.file_adapter(
            self.installation, context, replace(ident, **changes), writing,
            exclusive=exclusive, native_name=native_name)

    def test_stella_cart_properties_all_slots_and_owned_nvram_preserve_shared_eeprom(self):
        emulator = self.emulators / 'stella'
        emulator.mkdir()
        (self.local / 'emulatorLauncher.cfg').write_text(f'stella={emulator}\n')
        shared = emulator / 'nvram'
        shared.mkdir()
        sentinels = [shared / name for name in ('savekey_eeprom.dat', 'atarivox_eeprom.dat')]
        for path in sentinels:
            path.write_bytes(b'unrelated peripheral data')
        cases = [('state', str(slot), 'stella-state', 'state', f'.st{slot}')
                 for slot in range(10)]
        cases += [('save', 'battery', 'stella-cty-eeprom', 'nvram', '_eeprom.dat'),
                  ('save', 'flash', 'stella-fa2-flash', 'nvram', '_flash.dat')]
        for kind, slot, format, directory, suffix in cases:
            with self.subTest(kind=kind, slot=slot, format=format):
                adapter = self.native_adapter('stella', 'atari2600', '7.0', kind,
                                              slot, format, 'Native property (2)')
                self.assertEqual(adapter.path, emulator / directory / ('Native property (2)' + suffix))
                adapter.path.parent.mkdir(exist_ok=True)
                adapter.path.write_bytes(b'native opaque data')
                pack = self.root / 'artifact.zip'
                adapter.pack(pack)
                adapter.path.write_bytes(b'local progress')
                adapter.restore(pack)
                self.assertEqual(adapter.path.read_bytes(), b'native opaque data')
                self.assertTrue(any(p.read_bytes() == b'local progress'
                                    for p in adapter.path.parent.glob('*.backup-*')))
        for path in sentinels:
            self.assertEqual(path.read_bytes(), b'unrelated peripheral data')
        for name in ('savekey', 'AtariVox'):
            with self.assertRaisesRegex(NotImplementedError, 'Shared peripheral'):
                self.native_adapter('stella', 'atari2600', '7.0', 'save', 'battery',
                                    'stella-cty-eeprom', name)
        with self.assertRaisesRegex(NotImplementedError, 'shared storage'):
            self.native_adapter('stella', 'atari2600', '7.0', 'save', 'battery',
                                'stella-savekey', 'savekey')

    def test_stella_fixed_base_paths_do_not_treat_sqlite_screenshot_settings_as_states(self):
        import sqlite3
        emulator = self.emulators / 'stella'
        emulator.mkdir()
        (self.local / 'emulatorLauncher.cfg').write_text(f'stella={emulator}\n')
        with sqlite3.connect(emulator / 'stella.sqlite3') as db:
            db.execute('CREATE TABLE settings (setting TEXT PRIMARY KEY, value TEXT)')
            db.executemany('INSERT INTO settings VALUES (?, ?)',
                           [('statedir', str(self.root / 'wrong-states')),
                            ('snapsavedir', str(self.root / 'screenshots'))])
        adapter = self.native_adapter('stella', 'atari2600', '7.0', 'state',
                                      '0', 'stella-state', 'Property, not filename')
        self.assertEqual(adapter.path.parent, emulator / 'state')
        for name in (None, '../escape', 'nested/name', 'CON'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.native_adapter('stella', 'atari2600', '7.0', 'state',
                                    '0', 'stella-state', name)
        for slot in ('10', '-1', 'auto', '00'):
            with self.subTest(slot=slot), self.assertRaises(ValueError):
                self.native_adapter('stella', 'atari2600', '7.0', 'state',
                                    slot, 'stella-state', 'Property')
        with self.assertRaisesRegex(ValueError, 'native version'):
            self.native_adapter('stella', 'atari2600', '7.1', 'state',
                                '0', 'stella-state', 'Property')

    def test_supermodel_loader_name_not_archive_stem_and_all_slots_round_trip(self):
        emulator = self.root / 'custom-model3'
        (emulator / 'Config').mkdir(parents=True)
        (self.local / 'emulatorLauncher.cfg').write_text(f'supermodel={emulator}\n')
        games = emulator / 'Config/Games.xml'
        games.write_text('<games><game name="bassdx"/><game name="other"/></games>')
        # This build's Windows paths are compiled-in, not INI directory overrides.
        (emulator / 'Config/Supermodel.ini').write_text('[Global]\nSaveStatePath=wrong\n')
        version = '0d6fdd2c3b011b668e2148519e6e49acb979d2b7'
        cases = [('save', 'battery', 'supermodel-nvram', 'NVRAM', '.nv')]
        cases += [('state', str(slot), 'supermodel-state', 'Saves', f'.st{slot}')
                  for slot in range(10)]
        for kind, slot, format, directory, suffix in cases:
            with self.subTest(kind=kind, slot=slot):
                context = replace(self.context('supermodel', 'model3'),
                                  rom=str(self.root / 'Renamed archive.zip'))
                Path(context.rom).write_bytes(b'fixture archive')
                ident = identity(member='Renamed archive.zip', runtime='supermodel',
                                 core='supermodel', runtime_version=version, core_version=version,
                                 kind=kind, slot=slot, format=format)
                adapter = retrobat_saves.file_adapter(
                    self.installation, context, ident, lambda: False,
                    exclusive=True, native_name='bassdx')
                self.assertEqual(adapter.path, emulator / directory / ('bassdx' + suffix))
                adapter.path.parent.mkdir(exist_ok=True)
                other = adapter.path.parent / ('other' + suffix)
                other.write_bytes(b'other game')
                adapter.path.write_bytes(b'opaque block file')
                pack = self.root / 'artifact.zip'
                adapter.pack(pack)
                adapter.path.write_bytes(b'local')
                adapter.restore(pack)
                self.assertEqual(adapter.path.read_bytes(), b'opaque block file')
                self.assertEqual(other.read_bytes(), b'other game')
        for name in (None, 'Renamed archive', 'missing', '../bassdx'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.native_adapter('supermodel', 'model3', version, 'state',
                                    '0', 'supermodel-state', name)
        games.write_text('<games><game name="bassdx"/><game name="bassdx"/></games>')
        with self.assertRaisesRegex(ValueError, 'not unique'):
            self.native_adapter('supermodel', 'model3', version, 'state',
                                '0', 'supermodel-state', 'bassdx')
        games.unlink()
        with self.assertRaises(FileNotFoundError):
            self.native_adapter('supermodel', 'model3', version, 'state',
                                '0', 'supermodel-state', 'bassdx')

    def test_raine_both_systems_all_state_slots_preserve_gzip_and_shared_saves(self):
        import gzip
        emulator = self.root / 'custom-raine'
        (emulator / 'savedata').mkdir(parents=True)
        (self.local / 'emulatorLauncher.cfg').write_text(f'raine={emulator}\n')
        sentinels = [emulator / 'savedata' / name
                     for name in ('neogeo.saveram', 'kof98.saveram', 'kof98-neogeo.bin', 'kof98.bin')]
        for path in sentinels:
            path.write_bytes(b'unrelated shared save')
        payload = gzip.compress(b'opaque native state fixture', mtime=0)
        for system, prefix in (('neogeo', ''), ('neogeocd', 'ncd_')):
            for slot in map(str, range(10)):
                with self.subTest(system=system, slot=slot):
                    adapter = self.native_adapter('raine', system, '0.97.5', 'state',
                                                  slot, 'raine-state', 'kof98')
                    self.assertEqual(adapter.path, emulator / 'savegame' / (prefix + 'kof98.sv' + slot))
                    adapter.path.parent.mkdir(exist_ok=True)
                    adapter.path.write_bytes(payload)
                    pack = self.root / 'artifact.zip'
                    adapter.pack(pack)
                    adapter.path.write_bytes(b'local state')
                    adapter.restore(pack)
                    self.assertEqual(adapter.path.read_bytes(), payload)
            for slot in ('10', '-1', 'auto', '00'):
                with self.subTest(system=system, slot=slot), self.assertRaises(ValueError):
                    self.native_adapter('raine', system, '0.97.5', 'state',
                                        slot, 'raine-state', 'kof98')
            with self.assertRaisesRegex(NotImplementedError, 'format-aware'):
                self.native_adapter('raine', system, '0.97.5', 'save',
                                    'battery', 'raine-saveram', 'kof98')
        for path in sentinels:
            self.assertEqual(path.read_bytes(), b'unrelated shared save')

    def test_each_new_runtime_refuses_active_writers_versions_and_failed_replacement(self):
        cases = [('stella', 'atari2600', '7.0', 'stella-state', 'Cart name'),
                 ('supermodel', 'model3', '0d6fdd2c3b011b668e2148519e6e49acb979d2b7',
                  'supermodel-state', 'bassdx'),
                 ('raine', 'neogeo', '0.97.5', 'raine-state', 'kof98'),
                 ('raine', 'neogeocd', '0.97.5', 'raine-state', 'kof98')]
        for runtime, system, version, format, name in cases:
            with self.subTest(runtime=runtime, system=system):
                emulator = self.emulators / runtime
                emulator.mkdir(exist_ok=True)
                (self.local / 'emulatorLauncher.cfg').write_text(f'{runtime}={emulator}\n')
                if runtime == 'supermodel':
                    (emulator / 'Config').mkdir(exist_ok=True)
                    (emulator / 'Config/Games.xml').write_text('<games><game name="bassdx"/></games>')
                adapter = self.native_adapter(runtime, system, version, 'state', '0', format, name)
                adapter.path.parent.mkdir(exist_ok=True)
                adapter.path.write_bytes(b'native state')
                pack = self.root / 'artifact.zip'
                adapter.pack(pack)
                adapter.path.write_bytes(b'local progress')
                active = self.native_adapter(runtime, system, version, 'state', '0', format, name,
                                             writing=lambda: True)
                for operation in (active.discover, lambda: active.pack(pack),
                                  lambda: active.restore(pack)):
                    with self.assertRaises(RuntimeError):
                        operation()
                with patch.object(A.os, 'replace', side_effect=OSError('failed publication')):
                    with self.assertRaisesRegex(OSError, 'failed publication'):
                        adapter.restore(pack)
                self.assertEqual(adapter.path.read_bytes(), b'local progress')
                for field, value in (('runtime_version', 'different'), ('core_version', 'different'),
                                     ('os', 'linux')):
                    target = A.FileSaveAdapter(replace(adapter.identity, **{field: value}),
                                               adapter.path, lambda: False, exclusive=True)
                    with self.subTest(field=field), self.assertRaises(ValueError):
                        target.restore(pack)
                with self.assertRaisesRegex(ValueError, 'ownership'):
                    self.native_adapter(runtime, system, version, 'state', '0', format, name,
                                        exclusive=False)


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'a' / 'Game.state10'
        self.source.parent.mkdir()
        self.source.write_bytes(b'progress')
        guard = patch.object(emulator_saves, 'runtime_pids', return_value=[])
        self.idle_processes = guard
        self.idle_processes.start()
        self.addCleanup(guard.stop)
        self.adapter = A.FileSaveAdapter(identity(), self.source, lambda: False,
                                         exclusive=True, compatible_os={'windows', 'linux'})
        self.pack = self.root / 'state.zip'
        self.adapter.pack(self.pack)

    def test_two_installations_are_explicit_not_autodetected(self):
        target = self.root / 'b' / self.source.name
        other = A.FileSaveAdapter(identity(installation_id='esde-b'), target,
                                  lambda: False, exclusive=True)
        other.restore(self.pack)
        self.assertEqual(target.read_bytes(), b'progress')
        target.write_bytes(b'other progress')
        self.assertEqual(self.source.read_bytes(), b'progress')
        self.assertEqual(other.discover().installation_id, 'esde-b')
        self.assertEqual(A.FileSaveAdapter.read(self.pack).identity.installation_id, 'retrobat-a')

    def test_member_disc_region_core_version_and_slot_are_not_interchangeable(self):
        artifact = A.FileSaveAdapter.read(self.pack)
        for field, value in [('rom_file_id', 13), ('member', 'Game (USA)/Disc 2.cue'),
                             ('member', 'Game (Europe)/Disc 1.cue'), ('slot', '11'),
                             ('runtime', 'standalone'), ('runtime_version', '1.21.0'),
                             ('core', 'bsnes'), ('core_version', '1.64'),
                             ('format', 'unknown'), ('kind', 'save')]:
            with self.subTest(field=field, value=value):
                with self.assertRaisesRegex(ValueError, field):
                    self.adapter.compatibility(replace(artifact,
                                                       identity=replace(artifact.identity,
                                                                        **{field: value})))

    def test_compatible_windows_linux_round_trip_and_unproven_pair_rejected(self):
        target = A.FileSaveAdapter(identity(os='linux', installation_id='linux-a'),
                                  self.root / 'linux.state10', lambda: False,
                                  exclusive=True, compatible_os={'windows', 'linux'})
        target.restore(self.pack)
        linux_pack = self.root / 'linux.zip'
        target.pack(linux_pack)
        self.adapter.restore(linux_pack)
        self.assertEqual(self.source.read_bytes(), b'progress')
        unknown = A.FileSaveAdapter(identity(os='linux'), target.path,
                                   lambda: False, exclusive=True)
        with self.assertRaisesRegex(ValueError, 'no adapter evidence'):
            unknown.restore(self.pack)

    def test_pack_is_stable_and_tampering_is_rejected(self):
        second = self.root / 'second.zip'
        self.adapter.pack(second)
        self.assertEqual(self.pack.read_bytes(), second.read_bytes())
        with zipfile.ZipFile(self.pack) as z:
            manifest = z.read('identity.json')
        with zipfile.ZipFile(second, 'w') as z:
            z.writestr('identity.json', manifest)
            z.writestr('payload', b'corrupt')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            self.adapter.restore(second)
        self.assertEqual(self.source.read_bytes(), b'progress')
        unknown = json.loads(manifest)
        unknown['schema'] = 2
        with zipfile.ZipFile(second, 'w') as z:
            z.writestr('identity.json', json.dumps(unknown))
            z.writestr('payload', b'progress')
        with self.assertRaisesRegex(ValueError, 'Unsupported'):
            self.adapter.restore(second)
        self.assertEqual(self.source.read_bytes(), b'progress')

    def test_shared_cards_disks_and_containers_have_no_whole_file_fallback(self):
        for format in ('memory-card', 'hdd', 'userdata', 'container'):
            with self.subTest(format=format), self.assertRaisesRegex(ValueError, 'format-aware'):
                A.FileSaveAdapter(identity(format=format), self.source, lambda: False)

    def test_directory_round_trip_keeps_other_game_and_backup(self):
        directory = self.root / 'userdata' / 'game-a'
        directory.mkdir(parents=True)
        (directory / 'slot').write_bytes(b'old')
        other = directory.parent / 'game-b'
        other.mkdir()
        (other / 'slot').write_bytes(b'unrelated')
        adapter = A.DirectorySaveAdapter(identity(kind='save', slot='battery'),
                                         directory, lambda: False, exclusive=True)
        packed = self.root / 'directory.zip'
        adapter.pack(packed)
        (directory / 'slot').write_bytes(b'new')
        adapter.restore(packed)
        self.assertEqual((directory / 'slot').read_bytes(), b'old')
        self.assertEqual((other / 'slot').read_bytes(), b'unrelated')
        backup = next(directory.parent.glob('.game-a.backup-*'))
        self.assertEqual((backup / 'slot').read_bytes(), b'new')

    def test_writer_running_and_starting_during_transfer_are_rejected(self):
        with self.assertRaises(RuntimeError):
            with A.staged_file(self.source, lambda: True):
                self.fail('must not transfer')
        answers = iter([False, True])
        with self.assertRaises(RuntimeError):
            with A.staged_file(self.source, lambda: next(answers)) as staged:
                staged.write_bytes(b'new')
        self.assertEqual(self.source.read_bytes(), b'progress')

    def test_failed_transfer_and_backup_preserve_original(self):
        with self.assertRaises(OSError):
            with A.staged_file(self.source) as staged:
                staged.write_bytes(b'partial')
                raise OSError('transfer failed')
        with patch.object(A.shutil, 'copy2', side_effect=OSError('backup failed')):
            with self.assertRaisesRegex(OSError, 'backup failed'):
                self.adapter.restore(self.pack)
        self.assertEqual(self.source.read_bytes(), b'progress')
        self.assertEqual(list(self.source.parent.glob('*.part')), [])

    def test_repeated_restore_keeps_distinct_backups_and_native_contention(self):
        self.adapter.restore(self.pack)
        self.source.write_bytes(b'second')
        self.adapter.restore(self.pack)
        self.assertEqual({p.read_bytes() for p in self.source.parent.glob('*.backup-*')},
                         {b'progress', b'second'})
        with A.staged_file(self.source) as staged:
            staged.write_bytes(self.source.read_bytes())
            with self.assertRaisesRegex(RuntimeError, 'Another restore'):
                self.adapter.restore(self.pack)

    def test_portable_paths_and_case_collisions_rejected_before_any_write(self):
        destination = self.root / 'save'
        destination.mkdir()
        (destination / 'slot').write_bytes(b'old')
        for bad in ('../escape', '/absolute', 'C:/escape', 'save/../escape',
                    'save\\escape', 'save/CON', 'save/name.', 'save/name:stream',
                    '//server/share/file', '//?/C:/file', 'C:relative',
                    'save/COM\u00b9.dat', 'save/name\r\n'):
            with self.subTest(bad=bad), archive({'save/slot': b'new', bad: b'bad'}) as z:
                with self.assertRaises(ValueError):
                    A.restore_roots(z, {'save': destination})
                self.assertEqual((destination / 'slot').read_bytes(), b'old')
        with archive({'save/Slot': b'a', 'save/slot': b'b'}) as z:
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                A.restore_roots(z, {'save': destination})

    def test_failed_second_directory_swap_rolls_back_first_and_keeps_backups(self):
        one, two = self.root / 'one', self.root / 'two'
        for p in (one, two):
            p.mkdir()
            (p / 'slot').write_bytes(p.name.encode())
        real_replace = A.os.replace

        def fail_second(source, destination):
            if Path(destination) == two and Path(source).is_dir() and (
                    Path(source) / 'slot').read_bytes() == b'new':
                raise OSError('failed second commit')
            return real_replace(source, destination)

        with archive({'one/slot': b'new', 'two/slot': b'new'}) as z:
            with patch.object(A.os, 'replace', side_effect=fail_second):
                with self.assertRaisesRegex(OSError, 'second commit'):
                    A.restore_roots(z, {'one': one, 'two': two})
        self.assertEqual((one / 'slot').read_bytes(), b'one')
        self.assertEqual((two / 'slot').read_bytes(), b'two')
        self.assertEqual(len(list(self.root.glob('.*.backup-*'))), 2)

    def test_empty_subdirectories_survive_and_missing_roots_do_not_erase_saves(self):
        target = self.root / 'save'
        target.mkdir()
        (target / 'slot').write_bytes(b'old')
        other = self.root / 'other'
        other.mkdir()
        (other / 'slot').write_bytes(b'keep')
        with archive({'save/slot': b'new', 'save/empty/': b''}) as z:
            with self.assertRaisesRegex(ValueError, 'missing'):
                A.restore_roots(z, {'save': target, 'other': other})
        self.assertEqual((target / 'slot').read_bytes(), b'old')
        self.assertEqual((other / 'slot').read_bytes(), b'keep')
        with archive({'save/slot': b'new', 'save/empty/': b''}) as z:
            A.restore_roots(z, {'save': target})
        self.assertTrue((target / 'empty').is_dir())

    def test_psp_case_only_root_reuses_existing_folder(self):
        savedata = self.root / 'SAVEDATA'
        old = savedata / 'ULUS10064SLOT'
        old.mkdir(parents=True)
        (old / 'slot').write_bytes(b'old')
        packed = self.root / 'psp.zip'
        with zipfile.ZipFile(packed, 'w') as z:
            z.writestr('ulus10064slot/slot', b'new')
        restored = folder_saves.psp_restore(packed, savedata, 'ULUS10064')
        self.assertEqual(restored, [old])
        self.assertEqual((old / 'slot').read_bytes(), b'new')
        self.assertTrue(any((p / 'slot').read_bytes() == b'old'
                            for p in savedata.glob('.*.backup-*')))

    def test_copy_slot_created_during_transfer_is_not_overwritten(self):
        target = self.root / 'raced.state'
        real_link = A.os.link

        def competing_link(source, destination):
            target.write_bytes(b'local')
            return real_link(source, destination)

        with patch.object(A.os, 'link', side_effect=competing_link):
            with self.assertRaises(FileExistsError):
                with A.staged_file(target, replace_existing=False) as staged:
                    staged.write_bytes(b'remote')
        self.assertEqual(target.read_bytes(), b'local')

    def test_cleanup_failure_releases_file_and_directory_locks(self):
        original_unlink = Path.unlink

        def fail_part(path, *args, **kwargs):
            if path.suffix == '.part':
                raise PermissionError('sharing violation')
            return original_unlink(path, *args, **kwargs)

        with patch.object(Path, 'unlink', fail_part):
            with self.assertRaisesRegex(PermissionError, 'sharing'):
                with A.staged_file(self.source) as staged:
                    staged.write_bytes(b'new')
        with A.staged_file(self.source) as staged:
            staged.write_bytes(b'retry')
        target = self.root / 'directory'
        target.mkdir()
        (target / 'slot').write_bytes(b'old')
        with archive({'save/slot': b'new'}) as z:
            with patch.object(A.shutil, 'rmtree', side_effect=PermissionError('sharing violation')):
                with self.assertRaises(PermissionError):
                    A.restore_roots(z, {'save': target})
        with archive({'save/slot': b'retry'}) as z:
            A.restore_roots(z, {'save': target})
        self.assertEqual((target / 'slot').read_bytes(), b'retry')

    def test_failed_rollback_reports_retained_originals_and_releases_all_locks(self):
        one, two = self.root / 'one', self.root / 'two'
        for target in (one, two):
            target.mkdir()
            (target / 'slot').write_bytes(target.name.encode())
        real_replace = A.os.replace

        def fail_commit_and_rollback(source, destination):
            if Path(destination) == two:
                raise PermissionError('sharing violation')
            return real_replace(source, destination)

        with archive({'one/slot': b'new', 'two/slot': b'new'}) as z:
            with patch.object(A.os, 'replace', side_effect=fail_commit_and_rollback):
                with self.assertRaises(BaseExceptionGroup) as failure:
                    A.restore_roots(z, {'one': one, 'two': two})
        self.assertIn('rollback failed', str(failure.exception))
        self.assertEqual((one / 'slot').read_bytes(), b'one')
        retired = next(self.root.glob('.two.previous-*'))
        self.assertEqual((retired / 'slot').read_bytes(), b'two')
        with archive({'one/slot': b'retry', 'two/slot': b'retry'}) as z:
            A.restore_roots(z, {'one': one, 'two': two})
        self.assertEqual((two / 'slot').read_bytes(), b'retry')

    def test_process_crash_retains_recoverable_save_and_releases_native_lock(self):
        target = self.root / 'save'
        target.mkdir()
        (target / 'slot').write_bytes(b'old')
        packed = self.root / 'replacement.zip'
        with zipfile.ZipFile(packed, 'w') as z:
            z.writestr('save/slot', b'new')
        program = """
import os, sys, zipfile
from pathlib import Path
from romm_sync_engine import save_adapters as A
target, packed = map(Path, sys.argv[1:])
replace = A.os.replace
def crash_after_retiring(source, destination):
    replace(source, destination)
    if Path(source) == target:
        os._exit(23)
A.os.replace = crash_after_retiring
with zipfile.ZipFile(packed) as z:
    A.restore_roots(z, {'save': target})
"""
        result = subprocess.run([sys.executable, '-c', program, str(target), str(packed)],
                                cwd=Path(__file__).resolve().parents[1],
                                capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 23, result.stderr.decode())
        self.assertFalse(target.exists())
        backup = next(self.root.glob('.save.backup-*'))
        self.assertEqual((backup / 'slot').read_bytes(), b'old')
        retired = next(self.root.glob('.save.previous-*'))
        retired.rename(target)
        self.assertEqual((target / 'slot').read_bytes(), b'old')
        with zipfile.ZipFile(packed) as z:
            A.restore_roots(z, {'save': target})
        self.assertEqual((target / 'slot').read_bytes(), b'new')

    def test_file_and_directory_restores_share_destination_lock(self):
        target = self.root / 'save'
        target.mkdir()
        (target / 'slot').write_bytes(b'old')
        with self.assertRaisesRegex(RuntimeError, 'abort'):
            with A.staged_file(target):
                with archive({'save/slot': b'new'}) as z:
                    with self.assertRaisesRegex(RuntimeError, 'Another restore'):
                        A.restore_roots(z, {'save': target})
                raise RuntimeError('abort')
        self.assertEqual((target / 'slot').read_bytes(), b'old')

    def test_long_unicode_filename_restore_preserves_bytes_and_backup(self):
        target = self.root / ('\u6e38' * 70 + '.state10')
        target.write_bytes(b'old\r\n')
        with A.staged_file(target) as staged:
            staged.write_bytes(b'new\r\n')
        self.assertEqual(target.read_bytes(), b'new\r\n')
        self.assertTrue(any(p.read_bytes() == b'old\r\n'
                            for p in self.root.glob('*.backup-*')))

    def test_channel_conversion_failure_cleans_input_and_keeps_original(self):
        manager = AutoSyncManager.__new__(AutoSyncManager)
        manager._core_for_game = lambda game: 'core'
        manager.log = lambda message: None
        for result in (True, False, OSError('conversion failed')):
            with self.subTest(result=result):
                self.source.write_bytes(b'raw')
                def convert(unit, output, *args):
                    if isinstance(result, Exception):
                        raise result
                    if result:
                        Path(output).write_bytes(b'converted')
                    return result

                with patch.object(sync_core.save_convert, 'needs_conversion', return_value=True), \
                        patch.object(sync_core.save_convert, 'convert_into_core', side_effect=convert):
                    if isinstance(result, Exception) or result is False:
                        with self.assertRaises(OSError if isinstance(result, Exception) else ValueError):
                            with A.staged_file(self.source) as staged:
                                staged.write_bytes(b'raw')
                                manager._convert_channel_save(staged, self.source,
                                                              {'file_name': 'remote.zip'}, {})
                    else:
                        with A.staged_file(self.source) as staged:
                            staged.write_bytes(b'raw')
                            manager._convert_channel_save(staged, self.source,
                                                          {'file_name': 'remote.zip'}, {})
                self.assertEqual(list(self.source.parent.glob('.convert-*')), [])
                self.assertEqual(list(self.source.parent.glob('*.zip')), [])
                self.assertEqual(self.source.read_bytes(), b'converted' if result is True else b'raw')
        self.assertEqual(self.source.read_bytes(), b'raw')

    def test_overlapping_downloads_with_same_remote_name_are_isolated_and_cleaned(self):
        manager = AutoSyncManager.__new__(AutoSyncManager)
        manager.is_retroarch_running = lambda: False
        manager._ps2_card_path = lambda *args: self.source
        manager.retroarch = type('Retro', (), {'save_dirs': {}})()
        manager.log = lambda *args: None
        op = {'rom_id': 1, 'save_id': 2, 'file_name': '../escape.ps2'}
        downloading = False
        paths = []

        def download(save_id, kind, target, **kwargs):
            nonlocal downloading
            paths.append(Path(target))
            if downloading:
                Path(target).write_bytes(b'inner partial')
                return False
            downloading = True
            Path(target).write_bytes(b'outer partial')
            self.assertFalse(manager._restore_ps2_card(op, 'dev', 1))
            self.assertEqual(Path(target).read_bytes(), b'outer partial')
            return False

        manager.romm_client = type('Client', (), {'download_save_by_id': staticmethod(download)})()
        with patch.object(sync_core, 'cache_dir', return_value=self.root / 'cache'):
            self.assertFalse(manager._restore_ps2_card(op, 'dev', 1))
        self.assertFalse(any(path.exists() for path in paths))
        self.assertFalse((self.root / 'cache' / 'escape.ps2').exists())
        self.assertEqual(self.source.read_bytes(), b'progress')

    def test_psp_malformed_pack_cannot_delete_existing_slot(self):
        savedata = self.root / 'PSP' / 'SAVEDATA'
        old = savedata / 'ULUS10064OLD'
        old.mkdir(parents=True)
        (old / 'slot').write_bytes(b'keep')
        packed = self.root / 'bad-psp.zip'
        with zipfile.ZipFile(packed, 'w') as z:
            z.writestr('ULUS10064NEW/slot', b'new')
            z.writestr('ULUS10064NEW/../../escape', b'bad')
        with self.assertRaises(ValueError):
            folder_saves.psp_restore(packed, savedata, 'ULUS10064')
        self.assertEqual((old / 'slot').read_bytes(), b'keep')

    def test_native_windows_process_names_and_scan_errors(self):
        self.idle_processes.stop()
        class Process:
            info = {'pid': -1, 'name': 'renamed-core', 'status': 'running',
                    'cmdline': [r'C:\RetroBat\RetroArch.exe']}
        with patch.object(emulator_saves.psutil, 'process_iter', return_value=[Process()]):
            self.assertEqual(emulator_saves.runtime_pids('retroarch'), [-1])
            with patch.object(emulator_saves.os, 'name', 'nt'):
                self.assertEqual(emulator_saves._pids_named('retroarch'), [-1])
        with patch.object(emulator_saves.psutil, 'process_iter',
                          side_effect=emulator_saves.psutil.AccessDenied()):
            with self.assertRaises(emulator_saves.psutil.AccessDenied):
                emulator_saves.runtime_pids('retroarch')
        manager = AutoSyncManager.__new__(AutoSyncManager)
        manager.is_retroarch_running = lambda: False
        with patch.object(emulator_saves, 'runtime_pids',
                          side_effect=RuntimeError('ownership unknown')):
            with self.assertRaisesRegex(RuntimeError, 'ownership unknown'):
                with A.staged_file(self.source, manager._save_restore_writing):
                    self.fail('must not transfer when the scan failed')
        self.assertEqual(self.source.read_bytes(), b'progress')

    def test_manual_restore_failed_download_keeps_live_file_and_success_backs_up(self):
        ra = RetroArchInterface.__new__(RetroArchInterface)
        ra.resolve_restore_dest = lambda *a, **k: (self.source.parent, self.source.name)
        entry = {'id': 3}

        class Client:
            success = False

            def download_save_by_id(client, save_id, kind, path, **kwargs):
                Path(path).write_bytes(b'new' if client.success else b'partial')
                return client.success

            def fetch_screenshot_bytes(client, *args):
                return None

        client = Client()
        with patch.object(emulator_saves, 'runtime_pids', return_value=[]):
            self.assertFalse(ra.restore_save_version(client, {}, entry, 'states')['success'])
            self.assertEqual(self.source.read_bytes(), b'progress')
            client.success = True
            self.assertTrue(ra.restore_save_version(client, {}, entry, 'states')['success'])
        self.assertEqual(self.source.read_bytes(), b'new')
        self.assertEqual(next(self.source.parent.glob('*.backup-*')).read_bytes(), b'progress')

    def test_windows_member_matching_and_ambiguous_identical_stems(self):
        files = [{'id': 1, 'file_name': r'Game (USA)\Disc 1.cue'},
                 {'id': 2, 'file_name': r'Game (Europe)\Disc 1.cue'}]
        self.assertIsNone(rom_file_for_save(files, 'Disc 1'))
        self.assertEqual(rom_file_for_save(files[:1], 'Disc 1'), files[0])

    def test_discovery_and_copy_preserve_slots_above_nine(self):
        self.source.with_name('Game.state\u00b2').write_bytes(b'not a numbered slot')
        ra = RetroArchInterface.__new__(RetroArchInterface)
        ra.save_dirs = {'states': self.source.parent}
        ra.get_save_subdir_mode = lambda kind: 'flat'
        ra.emulator_directory_map = {}
        self.assertEqual([p['name'] for p in ra.get_save_files()['states']],
                         [self.source.name])
        handler = SaveFileHandler(lambda *args: None, 'states')
        self.assertTrue(handler.is_save_file(self.source))
        self.assertFalse(handler.is_save_file(str(self.source) + '.backup-123'))
        for slot in range(1, 10):
            self.source.with_name(f'Game.state{slot}').write_bytes(b'keep')
        folder, name = ra.resolve_restore_dest({}, {'file_name': 'Game.state'},
                                              'states', as_copy=True)
        self.assertEqual(folder, self.source.parent)
        self.assertEqual(name, 'Game.state11')
        self.source.with_name('GAME.STATE11').write_bytes(b'keep')
        folder, name = ra.resolve_restore_dest({}, {'file_name': 'Game.state'},
                                              'states', as_copy=True)
        self.assertEqual(name, 'Game.state12')
        with self.assertRaises(FileExistsError):
            with A.staged_file(self.source, replace_existing=False) as staged:
                staged.write_bytes(b'must not replace existing slot')
        self.assertEqual(self.source.read_bytes(), b'progress')


if __name__ == '__main__':
    unittest.main()
