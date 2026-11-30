"""Synthetic RetroArch contracts, not evidence of a playable core/version."""

import gzip
from dataclasses import replace
import json
import os
from pathlib import Path, PureWindowsPath
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zlib

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from link_support import make_link  # noqa: E402
_home = tempfile.TemporaryDirectory(prefix='ludo-retroarch-tests-', dir=ENGINE)
os.environ.update(HOME=_home.name, USERPROFILE=_home.name,
                  APPDATA=str(Path(_home.name) / 'roaming'),
                  LOCALAPPDATA=str(Path(_home.name) / 'local'))

from romm_sync_engine import retroarch_saves, save_adapters
from romm_sync_engine.sync_core import AutoSyncManager, RetroArchInterface, RomMClient, SaveFileHandler
from romm_sync_engine import save_channels, save_convert, sigil_saves
from romm_sync_engine.installations import InstallationProfile
from romm_sync_engine.retrobat_launcher import LaunchContext
from romm_sync_engine.save_adapters import FileSaveAdapter, SaveIdentity


class CoreFileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='core-files-', dir=_home.name)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.roms = self.root / 'roms'
        self.roms.mkdir()
        self.saves, self.states = self.root / 'saves', self.root / 'states'
        self.cfg = self.root / 'retroarch.cfg'
        self.cfg.write_text(
            'savefile_directory = ":/saves"\n'
            'savestate_directory = ":/states"\n'
            'sort_savefiles_enable = "true"\n', encoding='utf-8')
        self.profile = InstallationProfile(
            'retrobat-test', 'Test', 'retrobat', 'retrobat', 'retroarch',
            str(self.root), str(self.roms), str(self.saves),
            str(self.states), str(self.root / 'metadata'))
        self.fixture = json.loads((ENGINE / 'tests' / 'fixtures' / 'retroarch'
                                   / 'core-b2.json').read_text())

    def adapter(self, core, system, kind, slot, format, core_options=None,
                content_name='Game (USA).rom', *, subsystem=None):
        content = self.roms / system / content_name
        content.parent.mkdir(exist_ok=True)
        content.write_bytes(b'fixture, not playable content')
        context = LaunchContext(system, 'libretro', core, str(content), '', '', ())
        identity = SaveIdentity(
            1, content.relative_to(self.roms).as_posix(), self.profile.id,
            'retroarch', 'fixture-1', core, 'fixture-1', kind, slot, format, 'windows')
        return retroarch_saves.core_file_adapter(
            self.profile, context, identity, self.cfg, application_dir=self.root,
            core_options=core_options, subsystem=subsystem, exclusive=True)

    def test_every_manifest_variant_and_file_component(self):
        for issue, row in self.fixture.items():
            for system in row['systems']:
                with self.subTest(issue=issue, system=system):
                    saves = row.get('save_overrides', {}).get(system, row['saves'])
                    for format in saves:
                        adapter = self.adapter(
                            row['core'], system, 'save', format, format,
                            row.get('core_options', {}) | row.get('save_options', {}).get(system, {}),
                            row.get('content_name', 'Game (USA).rom'),
                            subsystem=row.get('subsystem'))
                        expected = self.saves / row['library']
                        self.assertEqual(adapter.path, expected / f'Game (USA).{format}')
                        adapter.path.parent.mkdir(parents=True, exist_ok=True)
                        adapter.path.write_bytes(b'emulator-specific opaque fixture')
                        envelope = self.root / 'artifact.zip'
                        adapter.pack(envelope)
                        adapter.path.write_bytes(b'local progress')
                        adapter.restore(envelope)
                        self.assertEqual(adapter.path.read_bytes(), b'emulator-specific opaque fixture')
                        self.assertTrue(list(adapter.path.parent.glob(adapter.path.name + '.backup-*')))
                        foreign = replace(adapter.identity, os='linux')
                        with self.assertRaisesRegex(ValueError, 'Cross-OS'):
                            adapter.compatibility(replace(adapter.read(envelope), identity=foreign))
                    for slot, suffix in (('quicksave', '.state'), ('slot1', '.state1'),
                                         ('slot42', '.state42'), ('auto', '.state.auto')):
                        capability = retroarch_saves.core_file_capability(
                            row['core'], system, 'state', 'retroarch-state',
                            row.get('core_options'), row.get('subsystem'))
                        supported = (row['states'] is True
                                     or isinstance(row['states'], list) and system in row['states'])
                        if not supported:
                            self.assertEqual(capability.state,
                                             'unsupported' if row['states'] is False else 'unknown')
                            with self.assertRaises(NotImplementedError):
                                self.adapter(row['core'], system, 'state', slot, 'retroarch-state')
                            continue
                        adapter = self.adapter(
                            row['core'], system, 'state', slot, 'retroarch-state',
                            row.get('core_options'), subsystem=row.get('subsystem'))
                        self.assertEqual(adapter.path, self.states / ('Game (USA)' + suffix))
                        png = adapter.path.with_name(adapter.path.name + '.png')
                        retroarch_saves.replace_artifacts({adapter.path: b'state', png: b'png'})
                        self.assertEqual(adapter.path.read_bytes(), b'state')
                        self.assertEqual(png.read_bytes(), b'png')
                        archive = self.root / 'state.zip'
                        adapter.pack(archive)
                        adapter.path.write_bytes(b'new local state')
                        adapter.restore(archive)
                        self.assertEqual(adapter.path.read_bytes(), b'state')
                    for format in ('srm', 'rtc', 'srm2', 'fs', 'nv', 'mcr', 'brm', 'rms', 'd64',
                                   'memcard', 'hdd', 'nand', 'container', 'unknown'):
                        if format in saves:
                            continue
                        with self.assertRaises(NotImplementedError):
                            self.adapter(row['core'], system, 'save', format, format)

    def test_cd_bram_requires_evidenced_per_game_option(self):
        for core, option in (
                ('genesis_plus_gx', 'genesis_plus_gx_system_bram'),
                ('genesis_plus_gx_wide', 'genesis_plus_gx_wide_system_bram')):
            with self.subTest(core=core):
                for options in (None, {option: 'per bios'}, {option: 'invalid'}):
                    with self.assertRaises(NotImplementedError):
                        self.adapter(core, 'megacd', 'save', 'brm', 'brm', options)
                adapter = self.adapter(core, 'megacd', 'save', 'brm', 'brm',
                                       {option: 'per game'})
                self.assertEqual(adapter.path.name, 'Game (USA).brm')
                adapter.path.parent.mkdir(parents=True, exist_ok=True)
                for shared in ('scd_U.brm', 'scd_E.brm', 'scd_J.brm', '128Kbit_cart.brm'):
                    (adapter.path.parent / shared).write_bytes(b'other games')
                adapter.path.write_bytes(b'per game')
                archive = self.root / 'bram.zip'
                adapter.pack(archive)
                adapter.path.write_bytes(b'local game')
                adapter.restore(archive)
                self.assertEqual(adapter.path.read_bytes(), b'per game')
                for shared in ('scd_U.brm', 'scd_E.brm', 'scd_J.brm', '128Kbit_cart.brm'):
                    self.assertEqual((adapter.path.parent / shared).read_bytes(), b'other games')

    def test_cd_bram_refuses_reserved_names_even_with_exclusive_attestation(self):
        for core, option in (
                ('genesis_plus_gx', 'genesis_plus_gx_system_bram'),
                ('genesis_plus_gx_wide', 'genesis_plus_gx_wide_system_bram')):
            directory = self.saves / retroarch_saves.CORE_FILE_POLICIES[core][0]
            directory.mkdir(parents=True)
            for stem in ('scd_U', 'SCD_e', 'scd_J', '128Kbit_cart', '256Kbit_cart',
                         '512Kbit_cart', '1Mbit_cart', '2Mbit_cart', '4Mbit_cart',
                         'Another Game_128Kbit_cart', 'Another Game_4Mbit_cart'):
                with self.subTest(core=core, stem=stem):
                    shared = directory / f'{stem}.brm'
                    shared.write_bytes(b'unrelated progress')
                    with self.assertRaisesRegex(ValueError, 'reserved BRAM'):
                        self.adapter(core, 'megacd', 'save', 'brm', 'brm',
                                     {option: 'per game'}, f'{stem}.chd')
                    self.assertEqual(shared.read_bytes(), b'unrelated progress')

    def test_selected_installation_member_and_version_are_not_inferred(self):
        adapter = self.adapter('gambatte', 'gb', 'save', 'srm', 'srm')
        adapter.path.parent.mkdir(parents=True)
        adapter.path.write_bytes(b'sram')
        archive = self.root / 'artifact.zip'
        adapter.pack(archive)
        for field, value in (('core_version', 'different'), ('runtime_version', 'different'),
                             ('member', 'gb/Other.rom'), ('slot', 'rtc')):
            with self.subTest(field=field), self.assertRaises(ValueError):
                adapter.compatibility(replace(adapter.read(archive),
                                              identity=replace(adapter.identity, **{field: value})))
        context = LaunchContext('gb', 'libretro', 'gambatte',
                                str(self.roms / 'gb' / 'Game (USA).rom'), '', '', ())
        with self.assertRaisesRegex(ValueError, 'member'):
            retroarch_saves.core_file_adapter(
                self.profile, context, replace(adapter.identity, member='gb/Other.rom'),
                self.cfg, application_dir=self.root)
        with self.assertRaisesRegex(ValueError, 'format-aware'):
            retroarch_saves.core_file_adapter(
                self.profile, context, adapter.identity, self.cfg, application_dir=self.root)
        with self.assertRaisesRegex(ValueError, 'installation/runtime'):
            retroarch_saves.core_file_adapter(
                replace(self.profile, runtime='other-runtime'), context,
                replace(adapter.identity, runtime='other-runtime'),
                self.cfg, application_dir=self.root, exclusive=True)
        foreign = self.root / 'other-install'
        foreign.mkdir()
        other_cfg = foreign / 'retroarch.cfg'
        other_cfg.write_text(self.cfg.read_text(), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'selected installation'):
            retroarch_saves.core_file_adapter(
                replace(self.profile, root=str(foreign)), context, adapter.identity,
                self.cfg, application_dir=self.root, exclusive=True)

    def test_geolith_native_saves_refuse_ambiguous_or_truncated_names(self):
        for content in ('Game.zip', 'Game.chd', 'A' * 124 + '.neo',
                        '\u00e9' * 62 + '.neo'):
            with self.subTest(content=content):
                with self.assertRaises((NotImplementedError, ValueError)):
                    self.adapter('geolith', 'neogeo', 'save', 'nv', 'nv',
                                 content_name=content)
        adapter = self.adapter('geolith', 'neogeo', 'save', 'nv', 'nv',
                               content_name='A' * 123 + '.neo')
        self.assertEqual(adapter.path.name, 'A' * 123 + '.nv')
        self.assertFalse(adapter.path.exists())
        # The core's destination buffer limit is absolute, so size the save
        # directory from this fixture root rather than assuming a long temp
        # path (a short Windows checkout root left a fixed 170 under limit).
        limit = retroarch_saves.CORE_NATIVE_SAVE_LIMITS['geolith'][2]
        overhead = len(str(self.root / 'x' / 'Game.srm').encode('utf-8')) - 1
        for length, truncated in ((limit - overhead, False), (limit - overhead + 1, True)):
            deep = self.root / ('d' * length)
            self.assertLessEqual(length, 255)
            self.cfg.write_text(f'savefile_directory = "{deep}"\n', encoding='utf-8')
            with self.subTest(destination_bytes=overhead + length):
                if truncated:
                    with self.assertRaisesRegex(ValueError, 'destination would be truncated'):
                        self.adapter('geolith', 'neogeo', 'save', 'srm', 'srm',
                                     content_name='Game.neo')
                else:
                    adapter = self.adapter('geolith', 'neogeo', 'save', 'srm', 'srm',
                                           content_name='Game.neo')
                    self.assertEqual(len(str(adapter.path).encode('utf-8')), limit)
            self.assertFalse(deep.exists())

    def test_known_custom_containers_are_refused_without_touching_native_storage(self):
        for core, system, format, native, reason in (
                ('freej2me', 'j2me', 'rms',
                 self.saves / 'FreeJ2ME' / 'freej2me' / 'rms' / 'Same Suite' / 'progress',
                 'suite-name collisions'),
                ('frodo', 'c64', 'd64', self.roms / 'c64' / 'Mounted.d64',
                 'mounted image itself'),
                ('geolith', 'neogeo', 'mcr', self.saves / 'Geolith' / 'Game (USA).mcr',
                 'format-aware')):
            with self.subTest(core=core):
                native.parent.mkdir(parents=True, exist_ok=True)
                native.write_bytes(b'unrelated native progress')
                capability = retroarch_saves.core_file_capability(core, system, 'save', format)
                self.assertEqual(capability.state, 'unsupported')
                self.assertIn(reason, capability.reason)
                with self.assertRaises(NotImplementedError):
                    self.adapter(core, system, 'save', format, format)
                self.assertEqual(native.read_bytes(), b'unrelated native progress')

    def test_linked_or_unknown_launch_cannot_use_a_single_member_identity(self):
        row = self.fixture['62']
        for system in row['systems']:
            for kind, slot, format in (('save', 'srm', 'srm'),
                                       ('state', 'slot42', 'retroarch-state')):
                for options, subsystem, state in (
                        (None, '', 'unknown'),
                        ({}, '', 'unknown'),
                        ({'gearsystem_link_enable': 'Disabled'}, None, 'unknown'),
                        ({'gearsystem_link_enable': 'Enabled'}, '', 'unsupported'),
                        ({'gearsystem_link_enable': 'Disabled'}, 'gg_link_2p', 'unsupported')):
                    with self.subTest(system=system, kind=kind, options=options,
                                      subsystem=subsystem):
                        capability = retroarch_saves.core_file_capability(
                            row['core'], system, kind, format, options, subsystem)
                        self.assertEqual(capability.state, state)
                        with self.assertRaises(NotImplementedError):
                            self.adapter(row['core'], system, kind, slot, format,
                                         options, subsystem=subsystem)
        linked = self.saves / row['library'] / 'Game (USA).srm2'
        linked.parent.mkdir(parents=True)
        linked.write_bytes(b'screen two progress')
        with self.assertRaises(NotImplementedError):
            self.adapter(row['core'], 'gamegear', 'save', 'srm2', 'srm2',
                         row['core_options'], subsystem='')
        self.assertEqual(linked.read_bytes(), b'screen two progress')

    def test_system_generated_roots_and_session_relocation_for_every_variant(self):
        for row in self.fixture.values():
            for system in row['systems']:
                with self.subTest(core=row['core'], system=system):
                    policy = retroarch_saves.CORE_FILE_POLICIES.get(row['core'])
                    if policy is None:
                        self.assertEqual(retroarch_saves.core_file_capability(
                            row['core'], system, 'state', 'retroarch-state').state, 'unknown')
                        continue
                    self.cfg.write_text(
                        f'savefile_directory = ":/saves/{system}"\n'
                        f'savestate_directory = ":/saves/{system}/libretro.{row["core"]}"\n'
                        'sort_savefiles_enable = "false"\n', encoding='utf-8')
                    content = self.roms / system / 'Game (USA).rom'
                    roots = retroarch_saves.effective_directories(
                        self.cfg, content, policy[0], {}, self.root)
                    self.assertEqual(roots, {
                        'saves': self.saves / system,
                        'states': self.saves / system / f'libretro.{row["core"]}'})
                    relocated = self.root / 'configured-external' / system
                    roots = retroarch_saves.effective_directories(
                        self.cfg, content, policy[0], {}, self.root,
                        {'savefile_directory': str(relocated),
                         'savestate_directory': str(relocated / 'states')})
                    self.assertEqual(roots['saves'], relocated)
                    self.assertEqual(roots['states'], relocated / 'states')
                    self.assertFalse(relocated.exists())

    def test_failed_write_and_running_owner_preserve_original(self):
        adapter = self.adapter('gambatte', 'gb', 'save', 'rtc', 'rtc')
        adapter.path.parent.mkdir(parents=True)
        adapter.path.write_bytes(b'uploaded clock')
        archive = self.root / 'clock.zip'
        adapter.pack(archive)
        adapter.path.write_bytes(b'local clock')
        adapter.writing = lambda: True
        with self.assertRaisesRegex(RuntimeError, 'running'):
            adapter.restore(archive)
        adapter.writing = lambda: False
        with patch('romm_sync_engine.save_adapters.os.replace',
                   side_effect=OSError('fixture sharing violation')):
            with self.assertRaisesRegex(OSError, 'sharing violation'):
                adapter.restore(archive)
        self.assertEqual(adapter.path.read_bytes(), b'local clock')
        backups = list(adapter.path.parent.glob(adapter.path.name + '.backup-*'))
        self.assertEqual([p.read_bytes() for p in backups], [b'local clock'])
        self.assertFalse(list(adapter.path.parent.glob('.ludo-save-*.part')))

    def test_each_core_uses_generated_and_game_override_roots(self):
        for row in self.fixture.values():
            core = row['core']
            if core not in retroarch_saves.CORE_FILE_POLICIES:
                continue
            library = row['library']
            folder = self.root / 'config' / library
            folder.mkdir(parents=True, exist_ok=True)
            (folder / 'Game (USA).cfg').write_text(
                'savefile_directory = ":/game-saves"\n'
                'sort_savefiles_by_content_enable = "true"\n'
                'sort_savefiles_enable = "true"\n'
                'savestate_directory = ":/game-states"\n'
                'sort_savestates_by_content_enable = "true"\n'
                'sort_savestates_enable = "true"\n', encoding='utf-8')
            for system in row['systems']:
                supported = (row['states'] is True
                             or isinstance(row['states'], list) and system in row['states'])
                with self.subTest(core=core, system=system):
                    saves = row.get('save_overrides', {}).get(system, row['saves'])
                    options = row.get('core_options', {}) | row.get('save_options', {}).get(system, {})
                    for format in saves:
                        adapter = self.adapter(
                            core, system, 'save', format, format, options,
                            row.get('content_name', 'Game (USA).rom'),
                            subsystem=row.get('subsystem'))
                        self.assertEqual(adapter.path, self.root / 'game-saves'
                                         / system / library / f'Game (USA).{format}')
                        self.assertFalse(adapter.path.exists())
                    if not supported:
                        with self.assertRaises(NotImplementedError):
                            self.adapter(core, system, 'state', 'slot42', 'retroarch-state')
                        continue
                    adapter = self.adapter(
                        core, system, 'state', 'slot42', 'retroarch-state',
                        row.get('core_options'), subsystem=row.get('subsystem'))
                    self.assertEqual(adapter.path, self.root / 'game-states'
                                     / system / library / 'Game (USA).state42')
                    self.assertFalse(adapter.path.exists())
        for slot in ('slot0', 'slot01', 'slot-1', '../state', 'slot1.png'):
            with self.subTest(slot=slot), self.assertRaises(ValueError):
                self.adapter('gambatte', 'gb', 'state', slot, 'retroarch-state')
class CoreLayoutTests(unittest.TestCase):
    # Independent manifest fixtures include every variant in #98 through #122.
    cases = (
        ('mesen', 'Mesen', ('fds', 'nes'), (('.ips',), ('.srm',)), True),
        ('mesen-s', 'Mesen-S', ('gb', 'satellaview', 'sgb', 'snes', 'snes-msu1'), (('.srm',),) * 5, True),
        ('mgba', 'mGBA', ('gba', 'sgb'), (('.srm',), ('.srm', '.rtc')), True),
        ('mupen64plus_next', 'Mupen64Plus-Next', ('n64', 'n64dd'), (('.srm',), None), True),
        ('nekop2', 'Neko Project II', ('pc98',), (None,), True),
        ('neocd', 'NeoCD', ('neogeocd',), (('.srm',),), True),
        ('nestopia', 'Nestopia', ('fds', 'nes'), (('.sav',), ('.srm',)), True),
        ('noods', 'NooDS', ('nds',), (('.sav',),), True),
        ('np2kai', 'Neko Project II kai', ('pc98',), (None,), True),
        ('o2em', 'O2EM', ('odyssey2',), (None,), True),
        ('opera', 'Opera', ('3do',), (('.srm',),), True),
        ('parallel_n64', 'ParaLLEl N64', ('n64', 'n64dd'), (('.srm',), None), True),
        ('pcsx2', 'pcsx2', ('ps2',), (None,), True),
        ('pcsx_rearmed', 'PCSX-ReARMed', ('psx',), (None,), True),
        ('pd777', 'PD777', ('cassettevision',), (None,), False),
        ('picodrive', 'PicoDrive', ('gamegear', 'mastersystem', 'megacd', 'megadrive', 'sega32x'),
         (('.srm',), ('.srm',), None, ('.srm',), ('.srm',)), True),
        ('pokemini', 'PokeMini', ('pokemini',), (('.eep',),), True),
        ('potator', 'Potator', ('supervision',), (None,), True),
        ('ppsspp', 'PPSSPP', ('psp',), (None,), True),
        ('prosystem', 'ProSystem', ('atari7800',), (None,), True),
        ('puae', 'PUAE', ('amiga1200', 'amiga4000', 'amiga500', 'amigacd32', 'amigacdtv'),
         (None, None, None, ('.nvr',), ('.nvr',)), True),
        ('px68k', 'PX68K', ('x68000',), (None,), True),
        ('quasi88', 'QUASI88', ('pc88',), (('.srm',),), True),
        ('race', 'RACE', ('ngp', 'ngpc'), (('.ngf',),) * 2, True),
        ('same_cdi', 'SAME_CDI', ('cdi',), (None,), True),
    )

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=_home.name)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.profile = InstallationProfile(
            'fixture', 'Fixture RetroBat', 'retrobat', 'retrobat', 'retroarch',
            str(self.root), str(self.root / 'roms'), str(self.root / 'saves'),
            str(self.root / 'states'), str(self.root / 'metadata'))
        self.cfg = self.root / 'retroarch.cfg'
        self.cfg.write_text(
            f'savefile_directory = "{self.root / "saves"}"\n'
            f'savestate_directory = "{self.root / "states"}"\n', encoding='utf-8')

    def identity(self, core, member, kind, slot='battery'):
        return SaveIdentity(42, member, 'fixture', 'retroarch', 'fixture-1',
                            core, 'fixture-1', kind, slot, 'opaque-fixture', 'windows')

    def test_every_manifest_variant_resolves_and_roundtrips_or_refuses(self):
        options = {'nestopia_fds_savefile_format': 'sav_ups',
                   'opera_nvram_storage': 'per game',
                   'neocd_per_content_saves': 'On',
                   'puae_shared_nvram': 'disabled',
                   'q88_save_to_disk_image': 'disabled'}
        for core, library, systems, suffixes, states in self.cases:
            for system, extensions in zip(systems, suffixes, strict=True):
                with self.subTest(core=core, system=system):
                    extension = 'd88' if core == 'quasi88' else 'rom'
                    member = f'{system}/Game (USA).{extension}'
                    content = Path(self.profile.roms) / member
                    content.parent.mkdir(parents=True, exist_ok=True)
                    content.write_bytes(b'synthetic content')
                    folder = self.root / 'config' / library
                    folder.mkdir(parents=True, exist_ok=True)
                    override = self.root / 'outside' / core / system
                    self.assertFalse(override.exists())
                    (folder / 'Game (USA).cfg').write_text(
                        f'savefile_directory = "{override / "saves"}"\n'
                        f'savestate_directory = "{override / "states"}"\n',
                        encoding='utf-8')
                    for kind, slot, expected in (
                        ('save', 'battery', extensions),
                        ('state', 'quicksave', ('.state', '.state.png') if states else None),
                        ('state', 'slot42', ('.state42', '.state42.png') if states else None),
                        ('state', 'auto', ('.state.auto', '.state.auto.png') if states else None),
                    ):
                        identity = self.identity(core, member, kind, slot)
                        resolve = lambda: retroarch_saves.core_installation_artifact_paths(
                            self.profile, identity, system, content, self.cfg,
                            working_dir=self.root, options=options)
                        if expected is None:
                            with self.assertRaises(NotImplementedError):
                                resolve()
                            continue
                        paths = resolve()
                        root = override / ('saves' if kind == 'save' else 'states')
                        self.assertEqual(paths, tuple(root / ('Game (USA)' + s) for s in expected))
                        self.assertFalse(any(path.exists() for path in paths))
                        payloads = {path: b'synthetic artifact ' + path.name.encode() for path in paths}
                        other = root / 'Other game.srm'
                        other.parent.mkdir(parents=True, exist_ok=True)
                        other.write_bytes(b'another game must survive')
                        retroarch_saves.replace_artifacts(payloads)
                        for path in paths:
                            adapter = FileSaveAdapter(identity, path, lambda: False, exclusive=True)
                            archive = self.root / 'artifact.zip'
                            adapter.pack(archive)
                            path.write_bytes(b'changed locally')
                            with self.assertRaisesRegex(RuntimeError, 'Owning emulator'):
                                FileSaveAdapter(identity, path, lambda: True,
                                                exclusive=True).restore(archive)
                            self.assertEqual(path.read_bytes(), b'changed locally')
                            adapter.restore(archive)
                            self.assertEqual(path.read_bytes(), payloads[path])
                            self.assertTrue(list(root.glob(path.name + '.backup-*')))
                        for path in paths:
                            path.write_bytes(b'changed pair')
                        retroarch_saves.replace_artifacts(payloads, backup=True)
                        for path in paths:
                            self.assertEqual(path.read_bytes(), payloads[path])
                            self.assertTrue(list(root.glob(path.name + '.local-*')))
                        self.assertEqual(other.read_bytes(), b'another game must survive')
                        for path in paths:
                            path.unlink()
                        for backup in (*root.glob('*.backup-*'), *root.glob('*.local-*')):
                            backup.unlink()

    def test_brief_variants_exist_in_pinned_retrobat_manifest(self):
        manifest = ET.parse(ENGINE.parent / 'docs/windows/sources/es_systems-8.3.1.cfg')
        for core, _, systems, _, _ in self.cases:
            listed = {system.findtext('name') for system in manifest.findall('system')
                      if any(node.text == core for node in system.findall(
                          "./emulators/emulator[@name='libretro']/cores/core"))}
            with self.subTest(core=core):
                self.assertEqual(set(systems), listed)

    def test_fds_formats_and_shared_or_unknown_options_are_not_guessed(self):
        names = retroarch_saves.core_artifact_names
        for mode, suffix in (('sav_ups', '.sav'), ('ups', '.ups'), ('ips', '.ips')):
            self.assertEqual(names('nestopia', 'fds', 'Game.fds', 'save',
                                   options={'nestopia_fds_savefile_format': mode}),
                             ('Game' + suffix,))
        for core, system, options in (
            ('nestopia', 'fds', {}), ('nestopia', 'fds', {'nestopia_fds_savefile_format': 'unknown'}),
            ('opera', '3do', {}), ('opera', '3do', {'opera_nvram_storage': 'shared'}),
            ('pcsx_rearmed', 'psx', {'pcsx_rearmed_memcard2': 'enabled'}),
            ('ppsspp', 'psp', {}), ('puae', 'amiga500', {}),
            ('neocd', 'neogeocd', {}),
            ('neocd', 'neogeocd', {'neocd_per_content_saves': 'Off'}),
            ('puae', 'amigacd32', {}), ('puae', 'amigacdtv', {}),
            ('puae', 'amigacd32', {'puae_shared_nvram': 'enabled'}),
            ('puae', 'amigacdtv', {'puae_shared_nvram': 'enabled'}),
        ):
            with self.subTest(core=core, options=options):
                with self.assertRaises(NotImplementedError):
                    names(core, system, 'Game.rom', 'save', options=options)
        with self.assertRaises(ValueError):
            names('mgba', 'nds', 'Game.nds', 'state')
        with self.assertRaises(ValueError):
            names('mgba', 'gba', 'Game.gba', 'state', 'slot0')
        with self.assertRaises(NotImplementedError):
            names('mgba', 'gba', 'Game.zip', 'save')
        with self.assertRaises(ValueError):
            names('mgba', 'gba', '../Game.gba', 'save')

    def test_selected_installation_and_exact_member_are_required(self):
        member = 'gba/Game (Europe).gba'
        content = Path(self.profile.roms) / member
        identity = self.identity('mgba', member, 'save')
        resolve = lambda path, config=self.cfg: retroarch_saves.core_installation_artifact_paths(
            self.profile, identity, 'gba', path, config, working_dir=self.root)
        with self.assertRaisesRegex(ValueError, 'exact RomM member'):
            resolve(content.with_name('Game (USA).gba'))
        alias = content.with_name('Game (USA).gba')
        content.parent.mkdir(parents=True)
        content.write_bytes(b'content')
        make_link(self, alias, content)
        with self.assertRaisesRegex(ValueError, 'exact RomM member'):
            resolve(alias)
        self.cfg.write_text('savefile_directory = "default"\n', encoding='utf-8')
        with self.assertRaisesRegex(NotImplementedError, 'unknown'):
            resolve(content)
        external = self.root / 'external.gba'
        external.write_bytes(b'content')
        content.unlink()
        make_link(self, content, external)
        with self.assertRaisesRegex(ValueError, 'exact RomM member'):
            resolve(content)

    def test_quasi88_differences_require_one_disk_and_explicit_mode(self):
        names = retroarch_saves.core_artifact_names
        options = {'q88_save_to_disk_image': 'disabled'}
        for member in ('Disk.d88', 'Disk.U88'):
            self.assertEqual(names('quasi88', 'pc88', member, 'save', options=options),
                             ('Disk.srm',))
        for member, settings in (
            ('Game.m3u', options), ('Disk.d88', {}),
            ('Disk.d88', {'q88_save_to_disk_image': 'enabled'}),
        ):
            with self.subTest(member=member, settings=settings):
                with self.assertRaises(NotImplementedError):
                    names('quasi88', 'pc88', member, 'save', options=settings)

    def test_shared_nvram_refusal_preserves_machine_and_other_game_files(self):
        for core, system, shared_name, options in (
            ('neocd', 'neogeocd', 'neocd.srm', {'neocd_per_content_saves': 'Off'}),
            ('puae', 'amigacd32', 'puae.nvr', {'puae_shared_nvram': 'enabled'}),
            ('puae', 'amigacdtv', 'puae_cdtv.nvr', {'puae_shared_nvram': 'enabled'}),
            ('opera', '3do', '3DO.nvram', {'opera_nvram_storage': 'shared'}),
        ):
            with self.subTest(core=core, system=system):
                shared = Path(self.profile.saves) / shared_name
                shared.parent.mkdir(parents=True, exist_ok=True)
                shared.write_bytes(b'machine storage')
                other = shared.parent / 'Other game.srm'
                other.write_bytes(b'other game')
                member = f'{system}/Game.rom'
                with self.assertRaises(NotImplementedError):
                    retroarch_saves.core_installation_artifact_paths(
                        self.profile, self.identity(core, member, 'save'), system,
                        Path(self.profile.roms) / member, self.cfg,
                        working_dir=self.root, options=options)
                self.assertEqual(shared.read_bytes(), b'machine storage')
                self.assertEqual(other.read_bytes(), b'other game')

    def test_launch_working_directory_and_session_override(self):
        member = 'gba/Game.gba'
        content = Path(self.profile.roms) / member
        identity = self.identity('mgba', member, 'save')
        cwd = self.root / 'emulators' / 'retroarch'
        cwd.mkdir(parents=True)
        self.cfg.write_text('savefile_directory = "../save data"\n', encoding='utf-8')
        resolve = lambda **kwargs: retroarch_saves.core_installation_artifact_paths(
            self.profile, identity, 'gba', content, self.cfg, working_dir=cwd, **kwargs)
        self.assertEqual(resolve(), (cwd / '../save data' / 'Game.srm',))
        session = self.root / 'session saves'
        self.assertEqual(resolve(session={'savefile_directory': str(session)}),
                         (session / 'Game.srm',))
        self.assertFalse(session.exists())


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
        self.manager.is_retroarch_running = lambda: self.ra.emulator_process_running()
        self.manager._save_restore_writing = lambda: self.ra.emulator_process_running()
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
        with self.assertRaisesRegex(ValueError, 'does not match'):
            self.manager._download_dir('states', self.game, 'Core B')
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

    def test_local_core_selects_download_folder_before_config_exists(self):
        self.cfg.unlink()
        self.ra.get_save_subdir_mode = lambda kind: 'core'
        self.manager._core_for_game = lambda game: 'Core A'
        self.assertEqual(self.manager._download_dir('saves', self.game, 'Core B'),
                         self.saves / 'Core A')
        with self.assertRaisesRegex(ValueError, 'does not match'):
            self.manager._download_dir('states', self.game, 'Core B')

    def test_missing_explicit_root_is_created_only_by_restore(self):
        dest = self.root / 'new save directory'
        self.override('Core A', f'savefile_directory = "{dest}"\n')
        self.assertEqual(self.manager._download_dir('saves', self.game, 'Core A'), dest)
        self.assertFalse(dest.exists())
        retroarch_saves.replace_artifacts({dest / 'Game.srm': b'sram'})
        self.assertEqual((dest / 'Game.srm').read_bytes(), b'sram')
        dest = self.root / 'not a directory'
        dest.write_bytes(b'file')
        self.override('Core A', f'savefile_directory = "{dest}"\n')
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
        self.assertEqual(expand(r'\\?\C:\save data'), PureWindowsPath(r'\\?\C:\save data'))
        self.assertEqual(expand(r'\\?\UNC\server\share\save'),
                         PureWindowsPath(r'\\?\UNC\server\share\save'))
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

        with patch.object(save_adapters.os, 'replace', side_effect=fail_png):
            with self.assertRaisesRegex(OSError, 'thumbnail'):
                retroarch_saves.replace_artifacts({dest: b'new', png: b'new png'}, backup=True)
        self.assertEqual(dest.read_bytes(), b'old state')
        self.assertEqual(png.read_bytes(), b'old thumbnail')
        self.assertEqual([p.read_bytes() for p in self.states.glob('Game.state.auto.local-*')],
                         [b'old state'])
        self.assertFalse([p for p in self.states.glob('.ludo-restore-*') if p.is_dir()])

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
            result = self.manager._write_channel_download(sync, 1, local, out, self.game)
        self.assertEqual(result.kind, 'failed')
        self.assertIn('conversion refused', result.reason)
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

    def test_rollback_failure_retains_originals_and_recovers_other_files(self):
        dests = [self.states / f'Game.state{n}' for n in range(3)]
        for n, dest in enumerate(dests):
            dest.write_bytes(f'old {n}'.encode())
        replace = os.replace

        def fail_write_and_rollback(src, dest):
            if Path(dest) == dests[2] or (
                    Path(dest) == dests[1] and Path(src).name.endswith('.original')):
                raise PermissionError('sharing violation')
            return replace(src, dest)

        with patch.object(save_adapters.os, 'replace', side_effect=fail_write_and_rollback):
            with self.assertRaisesRegex(OSError, 'retained recovery'):
                retroarch_saves.replace_artifacts(dict.fromkeys(dests, b'new'))
        self.assertEqual(dests[0].read_bytes(), b'old 0')
        self.assertEqual(dests[2].read_bytes(), b'old 2')
        recovery = list(self.states.glob('.ludo-restore-*/*.original'))
        self.assertIn(b'old 1', [p.read_bytes() for p in recovery])

    def test_restore_copy_refuses_slot_created_during_download(self):
        raced = self.states / 'Game.state1'

        class Api:
            def download_save_by_id(api, sid, kind, staged, **kwargs):
                Path(staged).write_bytes(b'downloaded')
                raced.write_bytes(b'created while downloading')
                return True

            def fetch_screenshot_bytes(api, *args):
                return None

        entry = {'id': 1, 'file_name': 'Game.state', 'slot': 'quicksave'}
        result = self.ra.restore_save_version(Api(), self.game, entry, 'states', as_copy=True)
        self.assertFalse(result['success'])
        self.assertEqual(raced.read_bytes(), b'created while downloading')

    def test_restore_copy_skips_orphan_thumbnail(self):
        (self.states / 'Game.state1.png').write_bytes(b'previous thumbnail')
        entry = {'file_name': 'Game.state', 'slot': 'quicksave'}
        self.assertEqual(self.ra.resolve_restore_dest(
            self.game, entry, 'states', as_copy=True)[1], 'Game.state2')

    def test_exclusive_copy_refuses_file_created_after_preflight(self):
        dest = self.states / 'Game.state1'
        fsync = os.fsync

        def concurrent_create(fd):
            fsync(fd)
            dest.write_bytes(b'concurrent state')

        with patch.object(save_adapters.os, 'fsync', side_effect=concurrent_create):
            with self.assertRaises(FileExistsError):
                retroarch_saves.replace_artifacts({dest: b'copy'}, overwrite=False)
        self.assertEqual(dest.read_bytes(), b'concurrent state')

    def test_same_core_rtc_download_never_changes_sram(self):
        dest = self.saves / 'Game.rtc'
        sram = self.saves / 'Game.srm'
        sram.write_bytes(b'game progress')
        self.manager._core_for_game = lambda game: 'gambatte'
        snapshot = {'save': {'id': 1, 'file_name': 'Game.rtc', 'emulator': 'gambatte'}}
        sync = SimpleNamespace(
            api=SimpleNamespace(save_content=lambda sid: b'clock'),
            finish_download=lambda *args: None)
        out = save_channels.ChannelOutcome('download', snapshot=snapshot)
        result = self.manager._write_channel_download(
            sync, 1, dest, out, {**self.game, 'platform_slug': 'gb'})
        self.assertEqual(result.kind, 'downloaded')
        self.assertEqual(dest.read_bytes(), b'clock')
        self.assertEqual(sram.read_bytes(), b'game progress')

    def test_watcher_reports_rtc_and_arbitrary_states_not_recovery_files(self):
        calls = []
        for kind, name in (('saves', 'Game.RTC'), ('states', 'Game.STATE42'),
                           ('states', 'Game.state.auto')):
            handler = SaveFileHandler(lambda *args: calls.append(args), kind)
            handler.on_modified(SimpleNamespace(is_directory=False, src_path=name))
            for suffix in ('.png', '.local-123', '.backup'):
                handler.on_modified(SimpleNamespace(
                    is_directory=False, src_path=name + suffix))
        self.assertEqual(calls, [('Game.RTC', 'saves'), ('Game.STATE42', 'states'),
                                 ('Game.state.auto', 'states')])

    def test_legacy_state_thumbnail_failure_leaves_pair_untouched(self):
        dest = self.states / 'Game (USA).state'
        png = dest.with_name(dest.name + '.png')
        dest.write_bytes(b'old state')
        png.write_bytes(b'old screenshot')
        entry = {'id': 1, 'file_name': dest.name, 'emulator': 'Core A',
                 'screenshot': {'download_path': '/missing'}}
        calls = []

        class Api:
            base_url = 'https://romm.example'
            session = SimpleNamespace(get=lambda *args, **kwargs: SimpleNamespace(
                status_code=200, json=lambda: {'user_states': [entry]}))

            def download_save_by_id(api, sid, kind, staged, **kwargs):
                calls.append(sid)
                Path(staged).write_bytes(b'new state')
                return True

            def fetch_screenshot_bytes(api, *args):
                return None

        self.ra.get_save_subdir_mode = lambda kind: 'flat'
        self.manager.parent_window = SimpleNamespace(
            get_overwrite_behavior=lambda: 'Always download from server')
        self.manager.settings = SimpleNamespace(get=lambda *args: '')
        self.manager.romm_client = Api()
        messages = []
        self.manager.log = messages.append
        self.manager.download_saves_for_specific_game(self.game, core_name='Core A')
        self.assertEqual(calls, [1], messages)
        self.assertEqual(dest.read_bytes(), b'old state')
        self.assertEqual(png.read_bytes(), b'old screenshot')

    def test_replacement_preserves_save_permissions(self):
        dest = self.saves / 'Game.srm'
        dest.write_bytes(b'old')
        dest.chmod(0o600)
        # Windows chmod controls read-only, not POSIX owner/group permissions.
        mode = dest.stat().st_mode & 0o777
        if os.name != 'nt':
            self.assertEqual(mode, 0o600)
        retroarch_saves.replace_artifacts({dest: b'new'})
        self.assertEqual(dest.read_bytes(), b'new')
        self.assertEqual(dest.stat().st_mode & 0o777, mode)

    def test_unicode_crlf_config_and_long_path_backup_roundtrip(self):
        folder = self.root
        for n in range(8):
            folder /= f'long-directory-{n}-with-save-data'
        folder /= 'Pok\u00e9mon \u65e5\u672c'
        self.cfg.write_bytes(b'\xef\xbb\xbf' + (
            f'savefile_directory = "{folder}"\r\n'
            'sort_savefiles_enable = "false"\r\n').encode('utf-8'))
        resolved = self.manager._download_dir('saves', self.game, 'Core A')
        self.assertEqual(resolved, folder)
        dest = resolved / ('\u65e5' * 50 + '.srm')
        retroarch_saves.replace_artifacts({dest: b'old'})
        retroarch_saves.replace_artifacts({dest: b'new'}, backup=True)
        self.assertEqual(dest.read_bytes(), b'new')
        backups = list(folder.glob('*.local-*'))
        self.assertEqual([p.read_bytes() for p in backups], [b'old'])
        retroarch_saves.replace_artifacts({dest: backups[0].read_bytes()})
        self.assertEqual(dest.read_bytes(), b'old')


class CoreEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=_home.name)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.app = self.root / 'emulators' / 'retroarch'
        self.app.mkdir(parents=True)
        self.config = self.app / 'retroarch.cfg'
        self.profile = InstallationProfile(
            'test', 'Test RetroBat', 'retrobat', 'retrobat', 'retroarch',
            str(self.root), str(self.root / 'roms'), str(self.root / 'saves'),
            str(self.root / 'states'), str(self.root / 'metadata'))
        self.config.write_text(
            'savefile_directory = ":/saves"\n'
            'savestate_directory = ":/states"\n'
            'sort_savefiles_enable = "false"\n'
            'sort_savestates_enable = "false"\n', encoding='utf-8')

    def inputs(self, core, system, kind='state', slot='slot42', format='retroarch-state'):
        content = self.root / 'roms' / system / f'Game {system} (USA).rom'
        content.parent.mkdir(parents=True, exist_ok=True)
        content.write_bytes(b'synthetic content, not a copyrighted ROM')
        context = LaunchContext(system, 'libretro', core, str(content), '', '', ())
        identity = SaveIdentity(
            17, content.relative_to(self.root / 'roms').as_posix(), self.profile.id,
            'retroarch', 'fixture-1.22.2', core, 'fixture-only', kind, slot, format, 'windows')
        return context, identity

    def resolve(self, context, identity, **kwargs):
        return retroarch_saves.resolve_core_artifacts(
            self.profile, context, identity, config_file=self.config,
            core_name='Actual library name', exclusive=True,
            home=self.root / 'home', working_dir=self.app, **kwargs)

    def test_every_researched_variant_matches_manifest_or_is_explicitly_refused(self):
        manifest = ET.parse(ENGINE.parent / 'docs/windows/sources/es_systems-8.3.1.cfg')
        for core, row in retroarch_saves.CORE_EVIDENCE.items():
            actual = {s.findtext('name') for s in manifest.getroot()
                      for e in s.findall('emulators/emulator') if e.get('name') == 'libretro'
                      for c in e.findall('cores/core') if c.text == core}
            expected = set(row['systems']) - set(row.get('unmanifested', ()))
            self.assertEqual(actual, expected, core)
            for system in row.get('unmanifested', ()):
                context, identity = self.inputs(core, system)
                with self.assertRaises(NotImplementedError):
                    self.resolve(context, identity)

    def test_every_variant_state_slots_and_thumbnail_roundtrip_or_explicit_refusal(self):
        for core, row in retroarch_saves.CORE_EVIDENCE.items():
            for system in row['systems']:
                with self.subTest(core=core, system=system):
                    context, identity = self.inputs(core, system)
                    if (row['savestate'] != 'true'
                            or system in row.get('unmanifested', ())
                            or system in row.get('unresolved_members', ())):
                        for slot in ('quicksave', 'slot0', 'slot42', 'auto'):
                            with self.assertRaises(NotImplementedError):
                                self.resolve(context, replace(identity, slot=slot))
                        continue
                    for slot, suffix in (('quicksave', '.state'), ('slot0', '.state'),
                                         ('slot42', '.state42'), ('auto', '.state.auto')):
                        paths = self.resolve(context, replace(identity, slot=slot))
                        dest = self.app / 'states' / (Path(context.rom).stem + suffix)
                        self.assertEqual(paths['payload'], dest)
                        self.assertEqual(paths['thumbnail'], Path(str(dest) + '.png'))
                        retroarch_saves.replace_artifacts(
                            {dest: b'synthetic state', paths['thumbnail']: b'synthetic PNG'},
                            backup=True)
                        self.assertEqual(dest.read_bytes(), b'synthetic state')
                        self.assertEqual(paths['thumbnail'].read_bytes(), b'synthetic PNG')
                    with self.assertRaisesRegex(ValueError, 'Unknown.*slot'):
                        self.resolve(context, replace(identity, slot='unrecognized'))

    def test_every_variant_save_is_documented_or_explicitly_unknown(self):
        for core, row in retroarch_saves.CORE_EVIDENCE.items():
            for system in row['systems']:
                with self.subTest(core=core, system=system):
                    formats = row.get('save_formats', {}).get(system, {})
                    if not formats:
                        context, identity = self.inputs(core, system, 'save', 'battery', 'srm')
                        with self.assertRaises(NotImplementedError):
                            self.resolve(context, identity)
                        continue
                    for slot, extension in formats.items():
                        context, identity = self.inputs(core, system, 'save', slot, extension)
                        dest = self.resolve(context, identity)['payload']
                        self.assertEqual(dest, self.app / 'saves'
                                         / f'{Path(context.rom).stem}.{extension}')
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        dest.write_bytes(b'original')
                        adapter = FileSaveAdapter(identity, dest, lambda: False, exclusive=True)
                        archive = self.root / 'artifact.zip'
                        adapter.pack(archive)
                        dest.write_bytes(b'changed')
                        adapter.restore(archive)
                        self.assertEqual(dest.read_bytes(), b'original')
                        self.assertTrue(list(dest.parent.glob(dest.name + '.backup-*')))
                        with self.assertRaisesRegex(ValueError, 'format'):
                            self.resolve(context, replace(identity, format='unknown'))

    def test_append_override_session_layers_and_launch_cwd(self):
        core, row = next((c, r) for c, r in retroarch_saves.CORE_EVIDENCE.items()
                         if r['savestate'] == 'true')
        context, identity = self.inputs(core, row['systems'][0])
        append = self.app / 'launch.cfg'
        append.write_text('savestate_directory = "./appended"\n'
                          'rgui_config_directory = ":/overrides"\n', encoding='utf-8')
        folder = self.app / 'overrides' / 'Actual library name'
        folder.mkdir(parents=True)
        (folder / 'Actual library name.cfg').write_text(
            'sort_savestates_enable = "true"\n', encoding='utf-8')
        (folder / (context.system + '.cfg')).write_text(
            'sort_savestates_by_content_enable = "true"\n', encoding='utf-8')
        (folder / f'{Path(context.rom).stem}.cfg').write_text(
            'savestate_directory = ":/game-specific"\n', encoding='utf-8')
        before = self.config.read_bytes()
        paths = self.resolve(context, identity, append_configs=(append,))
        self.assertEqual(paths['payload'], self.app / 'game-specific' / context.system
                         / 'Actual library name' / f'{Path(context.rom).stem}.state42')
        paths = self.resolve(context, identity, append_configs=(append,),
                             session={'savestate_directory': './session'})
        self.assertEqual(paths['payload'], self.app / 'session' / context.system
                         / 'Actual library name' / f'{Path(context.rom).stem}.state42')
        self.assertEqual(self.config.read_bytes(), before)

    def test_unknown_directories_never_fall_back_to_profile_or_another_installation(self):
        context, identity = self.inputs('81', 'zx81')
        self.config.write_text('savestate_directory = ""\n', encoding='utf-8')
        with self.assertRaisesRegex(NotImplementedError, 'directory is unknown'):
            self.resolve(context, identity)
        with self.assertRaisesRegex(ValueError, 'installation'):
            self.resolve(context, replace(identity, installation_id='other'))
        with self.assertRaisesRegex(ValueError, 'member'):
            self.resolve(context, replace(identity, member='zx81/Other.rom'))

    def test_every_variant_refuses_shared_storage_and_unresolved_subsystems(self):
        for core, row in retroarch_saves.CORE_EVIDENCE.items():
            for system in row['systems']:
                context, identity = self.inputs(core, system)
                with self.subTest(core=core, system=system):
                    with self.assertRaisesRegex(NotImplementedError, 'format-aware'):
                        self.resolve(context, identity, subsystem=True)
                    with self.assertRaisesRegex(NotImplementedError, 'format-aware'):
                        retroarch_saves.resolve_core_artifacts(
                            self.profile, context, identity, config_file=self.config,
                            core_name='Actual library name', exclusive=False)

    def test_known_linked_variants_cannot_claim_single_member_ownership(self):
        for core, system in (('DoubleCherryGB', 'gb2players'),
                             ('DoubleCherryGB', 'gbc2players'),
                             ('bsnes', 'sgb-msu1'), ('bsnes', 'sufami'),
                             ('bsnes_hd_beta', 'sgb-msu1')):
            context, identity = self.inputs(core, system)
            with self.subTest(core=core, system=system):
                with self.assertRaisesRegex(NotImplementedError, 'member set'):
                    self.resolve(context, identity, subsystem=False)

    def test_bk_source_overrides_malformed_metadata_without_enabling_disk_saves(self):
        context, identity = self.inputs('bk', 'bk')
        self.assertEqual(self.resolve(context, identity)['payload'],
                         self.app / 'states' / 'Game bk (USA).state42')
        context, identity = self.inputs('bk', 'bk', 'save', 'battery', 'srm')
        with self.assertRaisesRegex(NotImplementedError, 'format-aware'):
            self.resolve(context, identity)

    def test_hd_snes_sram_roundtrip_does_not_admit_gameboy_rtc(self):
        for system in ('snes', 'snes-msu1'):
            context, identity = self.inputs('bsnes_hd_beta', system, 'save', 'battery', 'srm')
            dest = self.resolve(context, identity)['payload']
            self.assertEqual(dest.name, f'Game {system} (USA).srm')
            with self.assertRaises(NotImplementedError):
                self.resolve(context, replace(identity, slot='rtc', format='rtc'))

    def test_arduous_eeprom_and_source_states_remain_separate_artifacts(self):
        context, identity = self.inputs('arduous', 'arduboy', 'save', 'battery', 'srm')
        dest = self.resolve(context, identity)['payload']
        dest.parent.mkdir(parents=True)
        original = bytes(range(256)) * 4
        dest.write_bytes(original)
        adapter = FileSaveAdapter(identity, dest, lambda: False, exclusive=True)
        archive = self.root / 'eeprom.zip'
        adapter.pack(archive)
        dest.write_bytes(b'\x00' * 1024)
        adapter.restore(archive)
        self.assertEqual(dest.read_bytes(), original)
        context, identity = self.inputs('arduous', 'arduboy')
        self.assertEqual(self.resolve(context, identity)['payload'].suffix, '.state42')
        self.assertEqual(dest.read_bytes(), original)

    def test_ardens_hash_container_is_not_misidentified_as_content_sram(self):
        context, identity = self.inputs('ardens', 'arduboy', 'save', 'battery', 'srm')
        shared = self.app / 'saves'
        shared.mkdir()
        native = shared / 'ardens_0123456789abcdef.save'
        native.write_bytes(b'EEPROM and FX container')
        with self.assertRaisesRegex(NotImplementedError, 'game hash'):
            self.resolve(context, identity)
        self.assertEqual(native.read_bytes(), b'EEPROM and FX container')
        self.assertFalse((shared / 'Game arduboy (USA).srm').exists())

    def test_same_stem_collision_is_refused_until_effective_roots_separate_it(self):
        context, identity = self.inputs('81', 'zx81')
        other = self.root / 'roms' / 'another-system' / 'GAME ZX81 (usa).bin'
        other.parent.mkdir(parents=True)
        other.write_bytes(b'an unrelated content member')
        with self.assertRaisesRegex(NotImplementedError, 'Same-stem'):
            self.resolve(context, identity)
        with self.config.open('a', encoding='utf-8') as config:
            config.write('sort_savestates_by_content_enable = "true"\n')
        self.assertEqual(self.resolve(context, identity)['payload'],
                         self.app / 'states' / 'zx81' / 'Game zx81 (USA).state42')
        self.assertEqual(other.read_bytes(), b'an unrelated content member')

    def test_content_and_destination_symlinks_cannot_alias_shared_storage(self):
        context, identity = self.inputs('81', 'zx81')
        content = Path(context.rom)
        outside = self.root / 'unowned.rom'
        outside.write_bytes(content.read_bytes())
        content.unlink()
        make_link(self, content, outside)
        with self.assertRaisesRegex(ValueError, 'escape or alias'):
            self.resolve(context, identity)
        content.unlink()
        content.write_bytes(b'synthetic content')
        shared = self.root / 'shared-storage'
        shared.mkdir()
        (shared / 'Game zx81 (USA).state42').write_bytes(b'unrelated state')
        make_link(self, self.app / 'states', shared, directory=True)
        with self.assertRaisesRegex(ValueError, 'shared storage'):
            self.resolve(context, identity)
        self.assertEqual((shared / 'Game zx81 (USA).state42').read_bytes(), b'unrelated state')

    def test_incomplete_rom_inventory_is_not_exclusive_ownership_evidence(self):
        context, identity = self.inputs('81', 'zx81')
        scandir = os.scandir

        def inaccessible(path):
            if Path(path) == self.root / 'roms':
                raise PermissionError('cannot enumerate owned content')
            return scandir(path)

        with patch.object(os, 'scandir', side_effect=inaccessible):
            with self.assertRaisesRegex(PermissionError, 'enumerate'):
                self.resolve(context, identity)
        unowned = self.root / 'unowned-roms'
        unowned.mkdir()
        make_link(self, self.root / 'roms' / 'linked-system', unowned, directory=True)
        with self.assertRaisesRegex(NotImplementedError, 'Linked ROM directories'):
            self.resolve(context, identity)

    def test_windows_reparse_directory_is_not_exclusive_storage(self):
        context, identity = self.inputs('81', 'zx81')
        lstat = Path.lstat

        def reparse(path, *args, **kwargs):
            if path == self.app / 'states':
                return SimpleNamespace(st_mode=save_adapters.stat.S_IFDIR,
                                       st_file_attributes=0x400)
            return lstat(path, *args, **kwargs)

        with patch.object(save_adapters.stat, 'FILE_ATTRIBUTE_REPARSE_POINT',
                          0x400, create=True), patch.object(Path, 'lstat', reparse):
            with self.assertRaisesRegex(ValueError, 'shared storage'):
                self.resolve(context, identity)

    def test_strict_slots_match_integer_frontend_naming_without_changing_legacy(self):
        context, identity = self.inputs('81', 'zx81')
        for slot, suffix in (('000', '.state'), ('slot000', '.state'),
                             ('slot0042', '.state42'), ('0042', '.state42'),
                             ('autosave', '.state.auto')):
            self.assertEqual(self.resolve(context, replace(identity, slot=slot))['payload'].name,
                             'Game zx81 (USA)' + suffix)
        for slot in ('slot-1', '-2', 'slot\u0661', '\u00b2'):
            with self.assertRaisesRegex(ValueError, 'Unknown.*slot'):
                self.resolve(context, replace(identity, slot=slot))
        self.assertEqual(retroarch_saves.state_filename('Game', 'slot0042'), 'Game.state0042')


if __name__ == '__main__':
    unittest.main()
