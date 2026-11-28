"""Per-manifest core fixtures, not emulator or Windows-device captures."""

from dataclasses import replace
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import retroarch_saves as R
from romm_sync_engine import save_adapters as S
from romm_sync_engine.installations import InstallationProfile
from romm_sync_engine.retrobat_launcher import LaunchContext
from romm_sync_engine.save_adapters import SaveIdentity


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).parent / 'fixtures' / 'retrobat-core-saves'
LIBRARIES = {
    'sameboy': 'SameBoy', 'sameduck': 'SameDuck', 'snes9x': 'Snes9x',
    'snes9x2005': 'Snes9x 2005', 'stella': 'Stella',
    'stella2014': 'Stella 2014', 'supermodel': 'Supermodel',
    'swanstation': 'SwanStation', 'tgbdual': 'TGB Dual',
    'theodore': 'theodore', 'uzem': 'Uzem', 'vecx': 'VecX',
    'vice_x128': 'VICE x128', 'vice_x64': 'VICE x64',
    'vice_x64sc': 'VICE x64sc', 'vice_xpet': 'VICE xpet',
    'vice_xplus4': 'VICE xplus4', 'vice_xvic': 'VICE xvic',
    'virtualjaguar': 'Virtual Jaguar', 'x1': 'x1',
    'yabasanshiro': 'YabaSanshiro', 'ymir': 'Emir',
}
OPTIONS = {'sameboy_dual': 'disabled', 'tgbdual_gblink_enable': 'disabled'}
SAVE_PARTS = {
    'sameboy': ('.srm', '.rtc'), 'snes9x': ('.srm',),
    'snes9x2005': ('.srm',), 'supermodel': ('.srm',),
    'tgbdual': ('.srm', '.rtc'), 'uzem': ('.srm',),
    'virtualjaguar': ('.srm',), 'ymir': ('.srm',),
}
STATE_REFUSALS = {
    ('sameboy', 'gb2players'), ('sameboy', 'gbc2players'),
    ('tgbdual', 'gb2players'), ('tgbdual', 'gbc2players'),
    ('stella2014', 'atari5200'),
}


class CoreFixtures(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='ludo-core-fixtures-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.app = self.root / 'emulators' / 'retroarch'
        self.app.mkdir(parents=True)
        self.config = self.app / 'retroarch.cfg'
        self.profile = InstallationProfile(
            'retrobat-a', 'Fixture A', 'retrobat', 'retrobat', 'retroarch',
            str(self.root), str(self.root / 'roms'), str(self.root / 'saves'),
            str(self.root / 'states'), str(self.root / 'metadata'))

    def launch(self, core, system, filename='Game (USA).bin'):
        member = f'{system}/{filename}'
        content = Path(self.profile.roms) / member
        content.parent.mkdir(parents=True, exist_ok=True)
        content.write_bytes(b'synthetic content identity')
        saves, states = self.root / 'saves' / system, self.root / 'states' / system / core
        self.config.write_text(
            (FIXTURES / 'retroarch-template.cfg').read_text(encoding='utf-8')
            + f'\n', encoding='utf-8')
        # Generated config is supplied as an effective launch overlay, not
        # fabricated from the untouched installation template.
        self.session = {
            'savefile_directory': str(saves), 'savestate_directory': str(states),
            'sort_savefiles_enable': 'false', 'sort_savestates_enable': 'false',
        }
        context = LaunchContext(system, 'libretro', core, str(content), '', '', ())
        identity = SaveIdentity(
            42, member, self.profile.id, 'retroarch', 'fixture-ra-version',
            core, 'fixture-core-hash', 'state', 'slot42', 'retroarch.state', 'windows')
        return context, identity, saves, states

    def adapter(self, context, identity, **kwargs):
        return R.core_artifact_adapter(
            self.profile, context, identity, self.config, lambda: False,
            library_name=LIBRARIES[context.core], core_options=OPTIONS,
            application_dir=self.app, session=self.session, **kwargs)

    def test_every_pinned_manifest_variant_roundtrips_or_refuses_without_writes(self):
        matrix = json.loads((ROOT / 'docs/windows/support-matrix.json').read_text())
        self.assertEqual(set(R.CORE_SAVE_LAYOUTS), set(LIBRARIES))
        for core in LIBRARIES:
            systems, suffixes = R.CORE_SAVE_LAYOUTS[core]
            variants = matrix['adapters']['CORE-' + core]
            self.assertEqual(set(variants), {f'{s}/libretro/{core}' for s in systems})
            for variant in variants:
                system, emulator, manifest_core = variant.split('/')
                self.assertEqual((emulator, manifest_core), ('libretro', core))
                context, identity, saves, states = self.launch(core, system)
                for kind in ('save', 'state'):
                    with self.subTest(core=core, system=system, kind=kind):
                        capability = R.core_artifact_capability(core, system, kind, OPTIONS)
                        available = (core, system) not in STATE_REFUSALS
                        if kind == 'save':
                            available &= core in SAVE_PARTS and (core, system) != ('virtualjaguar', 'jaguarcd')
                        self.assertEqual(capability.state == 'available', available)
                        parts = SAVE_PARTS.get(core, ('.srm',)) if kind == 'save' else ()
                        if kind == 'state':
                            parts = ('.state', '.state42', '.state.auto')
                        for suffix in parts:
                            slot = {'srm': 'srm', 'rtc': 'rtc',
                                    'state': 'quicksave', 'state42': 'slot42',
                                    'state.auto': 'auto'}[suffix[1:]]
                            artifact_id = replace(identity, kind=kind, slot=slot,
                                                  format='retroarch.state' if kind == 'state'
                                                  else 'retroarch' + suffix)
                            if not available:
                                before = sorted(str(p) for p in self.root.rglob('*'))
                                with self.assertRaises(NotImplementedError):
                                    self.adapter(context, artifact_id)
                                self.assertEqual(before, sorted(str(p) for p in self.root.rglob('*')))
                                continue
                            before = sorted(str(p) for p in self.root.rglob('*'))
                            adapter = self.adapter(context, artifact_id)
                            expected = (saves if kind == 'save' else states) / ('Game (USA)' + suffix)
                            self.assertEqual(adapter.path, expected)
                            self.assertEqual(before, sorted(str(p) for p in self.root.rglob('*')))
                            expected.parent.mkdir(parents=True, exist_ok=True)
                            expected.write_bytes(b'fixture progress')
                            other = expected.with_name('Other (Europe)' + suffix)
                            other.write_bytes(b'unrelated progress')
                            archive = self.root / 'artifact.zip'
                            adapter.pack(archive)
                            expected.write_bytes(b'old local progress')
                            adapter.restore(archive)
                            self.assertEqual(expected.read_bytes(), b'fixture progress')
                            self.assertEqual(other.read_bytes(), b'unrelated progress')
                            backups = list(expected.parent.glob(expected.name + '.backup-*'))
                            self.assertEqual(backups[-1].read_bytes(), b'old local progress')
                            # Roll back manually using the retained native bytes.
                            expected.write_bytes(backups[-1].read_bytes())
                            self.assertEqual(expected.read_bytes(), b'old local progress')

    def test_effective_generated_config_and_all_override_layers(self):
        for core, (systems, _) in R.CORE_SAVE_LAYOUTS.items():
            for system in systems:
                if R.core_artifact_capability(core, system, 'state', OPTIONS).state != 'available':
                    continue
                with self.subTest(core=core, system=system):
                    context, identity, _, _ = self.launch(core, system)
                    # This is the already generated config after retroarch.*
                    # settings; subsequent RA core/directory/game overrides win.
                    self.config.write_text(
                        f'savestate_directory = "{self.root / "generated"}"\n'
                        'sort_savestates_enable = "false"\n'
                        'auto_overrides_enable = "true"\n'
                        f'rgui_config_directory = "{self.app / "config"}"\n')
                    folder = self.app / 'config' / LIBRARIES[core]
                    folder.mkdir(parents=True, exist_ok=True)
                    (folder / (LIBRARIES[core] + '.cfg')).write_text(
                        'sort_savestates_enable = "true"\n')
                    (folder / (system + '.cfg')).write_text(
                        ('sort_savestates_enable = "true"\n'
                         if system == LIBRARIES[core] else '')
                        + 'sort_savestates_by_content_enable = "true"\n')
                    (folder / 'Game (USA).cfg').write_text(
                        'savestate_directory = "relative overrides"\n')
                    self.session = {}
                    adapter = self.adapter(context, identity, working_dir=self.root)
                    expected = (self.root / 'relative overrides' / system
                                / LIBRARIES[core] / 'Game (USA).state42')
                    self.assertEqual(adapter.path, expected)
                    self.assertFalse(expected.exists())

    def test_shared_containers_and_unknown_members_never_get_file_adapters(self):
        for core in ('swanstation', 'theodore', 'vice_x128', 'vice_x64',
                     'vice_x64sc', 'vice_xpet', 'vice_xplus4', 'vice_xvic',
                     'x1', 'yabasanshiro', 'stella'):
            for system in R.CORE_SAVE_LAYOUTS[core][0]:
                context, identity, saves, _ = self.launch(core, system)
                saves.mkdir(parents=True, exist_ok=True)
                for name in ('duckstation_shared_card_1.mcd', 'vice_work.d64',
                             'vice_printer.txt', 'backup.bin', 'Game (USA).srm'):
                    (saves / name).write_bytes(b'unrelated shared container')
                before = {p.name: p.read_bytes() for p in saves.iterdir()}
                with self.subTest(core=core, system=system):
                    with self.assertRaises(NotImplementedError):
                        self.adapter(context, replace(identity, kind='save',
                                                      slot='srm', format='retroarch.srm'))
                    self.assertEqual(before, {p.name: p.read_bytes() for p in saves.iterdir()})

    def test_link_modes_subsystems_archives_and_identity_are_not_guessed(self):
        context, identity, _, _ = self.launch('sameboy', 'gb')
        for core, key in (('sameboy', 'sameboy_dual'), ('tgbdual', 'tgbdual_gblink_enable')):
            for options in ({}, {key: 'enabled'}):
                self.assertEqual(R.core_artifact_capability(core, 'gb', 'save', options).state,
                                 'unknown')
        with self.assertRaises(NotImplementedError):
            self.adapter(context, identity, subsystem='gb_link_2p')
        with self.assertRaisesRegex(ValueError, 'member'):
            self.adapter(context, replace(identity, member='gb/Game (Europe).bin'))
        with self.assertRaisesRegex(ValueError, 'identity'):
            self.adapter(context, replace(identity, installation_id='other'))
        context, identity, _, _ = self.launch('snes9x', 'snes', 'Game.zip')
        with self.assertRaisesRegex(NotImplementedError, 'Archive'):
            self.adapter(context, identity)
        with self.assertRaises(ValueError):
            R.core_artifact_capability('snes9x', 'snes', 'nand')

    def test_unknown_roots_slots_formats_and_unproven_cross_os_are_rejected(self):
        context, identity, _, states = self.launch('snes9x', 'snes')
        self.session = {}
        with self.assertRaisesRegex(ValueError, 'directory is unknown'):
            self.adapter(context, identity)
        self.session = {'savestate_directory': str(states)}
        for slot in ('slot-1', 'slot01', 'slot0', '../other', 'quick'):
            with self.assertRaisesRegex(ValueError, 'slot'):
                self.adapter(context, replace(identity, slot=slot))
        adapter = self.adapter(context, identity)
        adapter.path.parent.mkdir(parents=True)
        adapter.path.write_bytes(b'progress')
        archive = self.root / 'artifact.zip'
        adapter.pack(archive)
        for field, value in (('os', 'linux'), ('core_version', 'other-hash'),
                             ('runtime_version', 'other-ra-version')):
            target = self.adapter(context, replace(identity, **{field: value}))
            with self.assertRaises(ValueError):
                target.restore(archive)
            self.assertEqual(adapter.path.read_bytes(), b'progress')

    def test_config_ownership_and_ambiguous_launch_cwd_are_rejected(self):
        context, identity, _, _ = self.launch('snes9x', 'snes')
        with self.assertRaisesRegex(ValueError, 'working directory'):
            self.adapter(context, identity, working_dir=Path('relative'))
        with tempfile.TemporaryDirectory(prefix='other-retrobat-') as other:
            other_config = Path(other) / 'retroarch.cfg'
            other_config.write_text('savestate_directory = "/other/states"\n')
            with self.assertRaisesRegex(ValueError, 'selected installation'):
                R.core_artifact_adapter(
                    self.profile, context, identity, other_config, lambda: False,
                    library_name='Snes9x', application_dir=self.app)

    def test_colliding_basenames_and_aliased_roots_refuse_without_writes(self):
        context, identity, saves, states = self.launch('snes9x', 'snes')
        for name in ('other/Game (USA).sfc', 'game (usa).smc'):
            other = Path(self.profile.roms) / 'snes' / name
            other.parent.mkdir(parents=True, exist_ok=True)
            other.write_bytes(b'other game')
            for kind in ('save', 'state'):
                selected = replace(identity, kind=kind, slot='srm' if kind == 'save' else 'slot42',
                                   format='retroarch.srm' if kind == 'save' else 'retroarch.state')
                with self.assertRaisesRegex(NotImplementedError, 'basename'):
                    self.adapter(context, selected)
                self.assertFalse(saves.exists())
                self.assertFalse(states.exists())
            other.unlink()
        other = Path(self.profile.roms) / 'gb' / 'Game (USA).gb'
        other.parent.mkdir()
        other.write_bytes(b'other system content')
        self.session['savestate_directory'] = str(self.root / 'custom shared states')
        with self.assertRaisesRegex(NotImplementedError, 'basename'):
            self.adapter(context, identity)
        self.assertFalse((self.root / 'custom shared states').exists())
        other.unlink()
        self.session['savestate_directory'] = str(states)
        with self.assertRaisesRegex(ValueError, 'system'):
            self.adapter(replace(context, system='satellaview'), identity)
        states.mkdir(parents=True)
        existing = states / 'Game (USA).state42'
        existing.write_bytes(b'aliased native state')
        with patch.object(R, '_is_link', side_effect=lambda path: Path(path) == states):
            with self.assertRaisesRegex(ValueError, 'Aliased'):
                self.adapter(context, identity)
        self.assertEqual(existing.read_bytes(), b'aliased native state')
        with patch.object(R.os, 'scandir', side_effect=PermissionError('unreadable content directory')):
            with self.assertRaisesRegex(PermissionError, 'unreadable'):
                self.adapter(context, identity)

    def test_emir_backup_ram_does_not_include_shared_smpc_or_standalone_files(self):
        context, identity, saves, _ = self.launch('ymir', 'saturn', 'Game.cue')
        selected = replace(identity, kind='save', slot='srm', format='retroarch.srm')
        adapter = self.adapter(context, selected)
        saves.mkdir(parents=True)
        adapter.path.write_bytes(b'synthetic per-content internal backup RAM')
        shared = {name: b'unrelated Saturn settings'
                  for name in ('smpc.bin', 'backup.bin', 'Other.srm')}
        for name, data in shared.items():
            (saves / name).write_bytes(data)
        archive = self.root / 'emir.zip'
        adapter.pack(archive)
        adapter.path.write_bytes(b'old backup RAM')
        adapter.restore(archive)
        self.assertEqual(adapter.path.read_bytes(), b'synthetic per-content internal backup RAM')
        self.assertEqual(shared, {name: (saves / name).read_bytes() for name in shared})
        with self.assertRaisesRegex(ValueError, 'battery part'):
            self.adapter(context, replace(selected, slot='smpc', format='retroarch.smpc'))

    def test_nonlaunchable_media_companions_are_not_save_collisions_or_payloads(self):
        cases = (
            ('snes9x', 'snes-msu1', 'Game.sfc', ('Game.msu', 'Game-1.pcm')),
            ('ymir', 'saturn', 'Game.cue', ('Game.bin',)),
        )
        for core, system, filename, names in cases:
            with self.subTest(core=core):
                context, identity, _, _ = self.launch(core, system, filename)
                companions = {Path(context.rom).with_name(name): b'unchanged media'
                              for name in names}
                for path, data in companions.items():
                    path.write_bytes(data)
                for kind in ('save', 'state'):
                    selected = replace(identity, kind=kind,
                                       slot='srm' if kind == 'save' else 'slot42',
                                       format='retroarch.srm' if kind == 'save' else 'retroarch.state')
                    adapter = self.adapter(context, selected)
                    adapter.path.parent.mkdir(parents=True, exist_ok=True)
                    adapter.path.write_bytes(b'owned progress')
                    archive = self.root / 'owned.zip'
                    adapter.pack(archive)
                    self.assertEqual(adapter.read(archive).payload, b'owned progress')
                    adapter.path.write_bytes(b'old progress')
                    adapter.restore(archive)
                    self.assertEqual(adapter.path.read_bytes(), b'owned progress')
                    self.assertEqual(companions, {p: p.read_bytes() for p in companions})

    def test_core_managed_media_and_eeprom_have_no_whole_file_fallback(self):
        cases = (
            ('stella', 'atari2600', 'Game.a26', 'srm',
             ('nvram/savekey_eeprom.dat', 'nvram/atarivox_eeprom.dat')),
            ('theodore', 'thomson', 'Game.fd', 'srm',
             ('thomson-printer.txt', 'roms/thomson/Other.k7')),
            ('vice_xvic', 'c20', 'Mega Cart.prg', 'nvr',
             ('saves/c20/Mega Cart.nvr', 'saves/c20/vice_work.d64')),
        )
        for core, system, filename, slot, names in cases:
            with self.subTest(core=core):
                context, identity, _, _ = self.launch(core, system, filename)
                for name in names:
                    path = self.root / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(b'private native storage')
                before = {p.relative_to(self.root): p.read_bytes()
                          for p in self.root.rglob('*') if p.is_file()}
                self.assertEqual(R.core_artifact_capability(core, system, 'save', OPTIONS).state,
                                 'unsupported')
                with self.assertRaises(NotImplementedError):
                    self.adapter(context, replace(identity, kind='save', slot=slot,
                                                  format='retroarch.' + slot),
                                 working_dir=self.root)
                self.assertEqual(before, {p.relative_to(self.root): p.read_bytes()
                                          for p in self.root.rglob('*') if p.is_file()})

    def test_explicit_second_installation_retains_same_filename_provenance(self):
        context, identity, _, _ = self.launch('snes9x', 'snes')
        source = self.adapter(context, identity)
        source.path.parent.mkdir(parents=True)
        source.path.write_bytes(b'source progress')
        archive = self.root / 'state.zip'
        source.pack(archive)
        with tempfile.TemporaryDirectory(prefix='second-retrobat-') as folder:
            root = Path(folder)
            content = root / 'roms' / identity.member
            content.parent.mkdir(parents=True)
            content.write_bytes(Path(context.rom).read_bytes())
            app = root / 'emulators' / 'retroarch'
            app.mkdir(parents=True)
            config = app / 'retroarch.cfg'
            config.write_text(f'savestate_directory = "{root / "states"}"\n')
            profile = replace(self.profile, id='retrobat-b', root=str(root),
                              roms=str(root / 'roms'), saves=str(root / 'saves'),
                              states=str(root / 'states'), metadata=str(root / 'metadata'))
            target = R.core_artifact_adapter(
                profile, replace(context, rom=str(content)),
                replace(identity, installation_id=profile.id), config, lambda: False,
                library_name='Snes9x', application_dir=app)
            target.restore(archive)
            self.assertEqual(target.path.name, source.path.name)
            self.assertEqual(target.path.read_bytes(), b'source progress')
            self.assertEqual(source.path.read_bytes(), b'source progress')
            self.assertEqual(target.discover().installation_id, 'retrobat-b')
            self.assertEqual(target.read(archive).identity.installation_id, 'retrobat-a')

    def test_state_thumbnail_pair_failure_and_running_writer_keep_originals(self):
        context, identity, _, _ = self.launch('uzem', 'uzebox')
        adapter = self.adapter(context, identity)
        state = adapter.path
        png = state.with_name(state.name + '.png')
        state.parent.mkdir(parents=True)
        state.write_bytes(b'old state')
        png.write_bytes(b'old picture')
        original = S.os.replace

        def fail_picture(source, destination):
            if Path(destination) == png:
                raise OSError('fixture paired write failure')
            return original(source, destination)

        with patch.object(S.os, 'replace', side_effect=fail_picture):
            with self.assertRaisesRegex(OSError, 'paired'):
                R.replace_artifacts({state: b'new state', png: b'new picture'}, backup=True)
        self.assertEqual(state.read_bytes(), b'old state')
        self.assertEqual(png.read_bytes(), b'old picture')
        archive = self.root / 'state.zip'
        adapter.pack(archive)
        adapter.writing = lambda: True
        with self.assertRaisesRegex(RuntimeError, 'running'):
            adapter.restore(archive)
        self.assertEqual(state.read_bytes(), b'old state')


if __name__ == '__main__':
    unittest.main()
