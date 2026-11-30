"""Per-variant synthetic contracts; no emulator or Windows runtime is executed."""

from dataclasses import replace
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))

from romm_sync_engine.retroarch_saves import (
    CORE_FILE_LAYOUTS, core_artifact_paths, effective_directories, replace_artifacts,
)
from romm_sync_engine.save_adapters import FileSaveAdapter, SaveIdentity


LIBRARIES = {
    'hatari': 'Hatari', 'hatarib': 'hatariB', 'holani': 'holani',
    'jollycv': 'JollyCV', 'kronos': 'Kronos', 'm2000': 'M2000',
    'mame': 'MAME', 'mame2000': 'MAME 2000',
    'mame2003_midway': 'MAME 2003 Midway', 'mame2010': 'MAME 2010',
    'mame2014': 'unverified library name',
    'mednafen_gba': 'Beetle GBA', 'mednafen_lynx': 'Beetle Lynx',
    'mednafen_ngp': 'Beetle NeoPop', 'mednafen_pce': 'Beetle PCE',
    'mednafen_pce_fast': 'Beetle PCE Fast', 'mednafen_pcfx': 'Beetle PC-FX',
    'mednafen_psx_hw': 'Beetle PSX HW', 'mednafen_saturn': 'Beetle Saturn',
    'mednafen_snes': 'Mednafen bSNES', 'mednafen_supergrafx': 'Beetle SuperGrafx',
    'mednafen_vb': 'Beetle VB', 'mednafen_wswan': 'Beetle WonderSwan',
    'melonds': 'melonDS', 'melondsds': 'melonDS DS',
}

EXPECTED_SAVE_NAMES = {
    'srm': 'Game (USA).srm', 'rtc': 'Game (USA).rtc',
    'flash': 'Game (USA).flash', 'sav': 'Game (USA).sav',
    'sav-md5': 'Game (USA).' + 'a' * 32 + '.sav',
    'eep-md5': 'Game (USA).' + 'a' * 32 + '.eep',
}


class CoreLayoutTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='ludo-core-b3-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.app = self.root / 'RetroBat' / 'emulators' / 'retroarch'
        self.app.mkdir(parents=True)
        self.cfg = self.app / 'retroarch.cfg'
        self.cfg.write_text('savefile_directory = ":/saves"\n'
                            'savestate_directory = ":/states"\n'
                            'rgui_config_directory = ":/config"\n'
                            'sort_savefiles_enable = "true"\n', encoding='utf-8')
        self.content = self.root / 'roms' / 'Disc set' / 'Game (USA).m3u'
        self.content.parent.mkdir(parents=True)
        self.content.write_text('disc1.chd\n', encoding='utf-8')

    def paths(self, core, system, kind, **kwargs):
        return core_artifact_paths(
            core, system, self.content, self.cfg, LIBRARIES[core], kind, {},
            application_dir=self.app, **kwargs)

    def override(self, library, name, text):
        path = self.app / 'config' / library / f'{name}.cfg'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')

    def test_every_manifest_variant_layers_slots_and_refusals(self):
        manifest = ET.parse(ROOT / 'docs/windows/sources/es_systems-8.3.1.cfg')
        variants = {
            core: {s.findtext('name') for s in manifest.getroot()
                   if any(c.text == core for c in s.findall(
                       './emulators/emulator[@name="libretro"]/cores/core'))}
            for core in LIBRARIES
        }
        self.assertEqual(set(CORE_FILE_LAYOUTS), set(LIBRARIES))
        for core, systems in variants.items():
            self.assertEqual(set(CORE_FILE_LAYOUTS[core][0]), systems)
            library = LIBRARIES[core]
            self.override(library, library, 'sort_savestates_enable = "true"\n')
            self.override(library, 'Disc set', 'sort_savestates_by_content_enable = "true"\n')
            self.override(library, 'Game (USA)', 'savestate_directory = ":/game states"\n')
            for system in sorted(systems):
                with self.subTest(core=core, system=system):
                    dirs = effective_directories(
                        self.cfg, self.content, library, {}, self.app)
                    expected = self.app / 'game states' / 'Disc set' / library
                    self.assertEqual(dirs['states'], expected)
                    self.assertEqual(dirs['saves'], self.app / 'saves' / library)
                    before = self.cfg.read_bytes()
                    if CORE_FILE_LAYOUTS[core][2] is True:
                        for slot, suffix in (('0', '.state'), ('1', '.state1'),
                                             ('42', '.state42'), ('auto', '.state.auto')):
                            paths = self.paths(core, system, 'state', slot=slot)
                            payload = expected / ('Game (USA)' + suffix)
                            self.assertEqual(paths, {
                                'payload': payload,
                                'thumbnail': payload.with_name(payload.name + '.png'),
                            })
                            replace_artifacts({payload: b'synthetic state',
                                               paths['thumbnail']: b'synthetic png'})
                            self.assertEqual(payload.read_bytes(), b'synthetic state')
                            self.assertEqual(paths['thumbnail'].read_bytes(), b'synthetic png')
                    else:
                        with self.assertRaises(NotImplementedError):
                            self.paths(core, system, 'state', slot='0')
                    with self.assertRaisesRegex(NotImplementedError, 'format-aware'):
                        self.paths(core, system, 'save', save_format='shared-card')
                    self.assertEqual(self.cfg.read_bytes(), before)

    def test_documented_save_names_and_versioned_roundtrip(self):
        cases = ((core, system, fmt, EXPECTED_SAVE_NAMES[fmt])
                 for core, (systems, formats, _) in CORE_FILE_LAYOUTS.items()
                 for system in systems for fmt in formats)
        for core, system, fmt, filename in cases:
            with self.subTest(core=core, system=system, format=fmt):
                target = self.paths(core, system, 'save', save_format=fmt,
                                    rom_md5='a' * 32, core_options={
                                        'gba_use_mednafen_save_method':
                                            'libretro' if fmt == 'srm' else 'mednafen',
                                    })['payload']
                self.assertEqual(target, self.app / 'saves' / LIBRARIES[core] / filename)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b'synthetic native bytes')
                identity = SaveIdentity(1, 'Disc set/Game (USA).m3u', 'win-a',
                                        'retroarch', 'fixture-runtime', core,
                                        'fixture-core', 'save', fmt, fmt, 'windows')
                adapter = FileSaveAdapter(identity, target, lambda: False, exclusive=True)
                archive = self.root / 'artifact.zip'
                adapter.pack(archive)
                target.write_bytes(b'previous data')
                adapter.restore(archive)
                self.assertEqual(target.read_bytes(), b'synthetic native bytes')
                self.assertIn(b'previous data', [
                    p.read_bytes() for p in target.parent.glob(target.name + '.backup-*')])
                foreign = FileSaveAdapter(replace(identity, os='linux'), target,
                                          lambda: False, exclusive=True)
                with self.assertRaisesRegex(ValueError, 'Cross-OS'):
                    foreign.restore(archive)
                wrong = FileSaveAdapter(replace(identity, core_version='different'), target,
                                        lambda: False, exclusive=True)
                with self.assertRaisesRegex(ValueError, 'core_version'):
                    wrong.restore(archive)
                self.assertEqual(target.read_bytes(), b'synthetic native bytes')

    def test_unknown_native_saves_are_not_sram_fallbacks(self):
        for core, (systems, formats, _) in CORE_FILE_LAYOUTS.items():
            if formats:
                continue
            for system in systems:
                with self.subTest(core=core, system=system), self.assertRaises(NotImplementedError):
                    self.paths(core, system, 'save', save_format='srm')
        for fmt in ('dldi_sd_card.bin', 'dsi_sd_card.bin', 'dsi_nand.bin',
                    'public.sav', 'private.sav', 'banner.sav'):
            with self.subTest(format=fmt), self.assertRaises(NotImplementedError):
                self.paths('melondsds', 'nds', 'save', save_format=fmt)

    def test_source_declared_frontend_absence_is_not_native_absence(self):
        for core in ('holani', 'mednafen_lynx', 'mame2000'):
            for system in CORE_FILE_LAYOUTS[core][0]:
                with self.subTest(core=core, system=system):
                    with self.assertRaisesRegex(NotImplementedError, 'no frontend save RAM'):
                        self.paths(core, system, 'save', save_format='srm')
        for slot in ('0', '1', '42', 'auto'):
            with self.subTest(slot=slot), self.assertRaisesRegex(
                    NotImplementedError, 'source declares no serialization'):
                self.paths('mame2000', 'mame', 'state', slot=slot)

    def test_mame_frontend_states_never_replace_native_driver_storage(self):
        loaded = self.content.with_name('mk2.zip')
        for core, relative in (
                ('mame', 'mame/nvram/unrelated-data.bin'),
                ('mame2003_midway', 'mame2003/nvram/mk2.nv')):
            native = self.app / 'saves' / LIBRARIES[core] / relative
            native.parent.mkdir(parents=True, exist_ok=True)
            native.write_bytes(b'native driver-owned data')
            for system in CORE_FILE_LAYOUTS[core][0]:
                with self.subTest(core=core, system=system):
                    paths = core_artifact_paths(
                        core, system, loaded, self.cfg, LIBRARIES[core], 'state', {},
                        application_dir=self.app, slot='42')
                    self.assertEqual(paths['payload'].name, 'mk2.state42')
                    self.assertEqual(paths['thumbnail'].name, 'mk2.state42.png')
                    replace_artifacts({paths['payload']: b'frontend state',
                                       paths['thumbnail']: b'frontend PNG'})
                    for fmt in ('nv', 'nvram', 'memcard', 'diff', 'sta', 'auto.sta'):
                        with self.subTest(format=fmt), self.assertRaisesRegex(
                                NotImplementedError, 'format-aware'):
                            core_artifact_paths(
                                core, system, loaded, self.cfg, LIBRARIES[core], 'save', {},
                                application_dir=self.app, save_format=fmt)
                    self.assertEqual(native.read_bytes(), b'native driver-owned data')

    def test_hash_member_roots_and_invalid_inputs_fail_explicitly(self):
        for md5 in (None, 'a' * 31, 'A' * 32, '../other', 'archive-sha256'):
            with self.subTest(md5=md5), self.assertRaisesRegex(ValueError, 'ROM MD5'):
                self.paths('mednafen_gba', 'gba', 'save', save_format='sav-md5', rom_md5=md5,
                           core_options={'gba_use_mednafen_save_method': 'mednafen'})
        with self.assertRaisesRegex(NotImplementedError, 'save_method is unknown'):
            self.paths('mednafen_gba', 'gba', 'save', save_format='srm')
        with self.assertRaisesRegex(ValueError, 'does not match'):
            self.paths('mednafen_gba', 'gba', 'save', save_format='sav-md5',
                       core_options={'gba_use_mednafen_save_method': 'libretro'})
        for slot in (None, '-1', 'quicksave', 'slot42', '../other'):
            with self.subTest(slot=slot), self.assertRaises(ValueError):
                self.paths('jollycv', 'colecovision', 'state', slot=slot)
        with self.assertRaises(ValueError):
            self.paths('jollycv', 'nds', 'state', slot='0')
        with self.assertRaises(NotImplementedError):
            core_artifact_paths('unresearched', 'nds', self.content, self.cfg,
                                'Unresearched', 'state', {}, slot='0')
        with self.assertRaises(ValueError):
            self.paths('jollycv', 'colecovision', 'disk')
        self.cfg.write_text('savestate_directory = ""\n', encoding='utf-8')
        with self.assertRaisesRegex(NotImplementedError, 'directory is unknown'):
            self.paths('jollycv', 'colecovision', 'state', slot='0')
        for library, content in (('../foreign', self.content), ('', self.content),
                                 ('JollyCV/', self.content),
                                 ('JollyCV', self.content.with_name('set.zip#game.rom')),
                                 ('JollyCV', Path('relative.rom'))):
            with self.subTest(library=library, content=content), self.assertRaises(ValueError):
                core_artifact_paths('jollycv', 'colecovision', content, self.cfg,
                                    library, 'state', {}, slot='0')
        with self.assertRaisesRegex(ValueError, 'directory must be absolute'):
            core_artifact_paths('jollycv', 'colecovision', self.content, self.cfg,
                                'JollyCV', 'state', {'states': Path('relative')},
                                slot='0')

    def test_session_member_overrides_and_two_installations(self):
        self.override('melonDS', 'disc1', 'savefile_directory = ":/disc saves"\n')
        loaded = self.content.with_name('disc1.chd')
        result = core_artifact_paths(
            'melonds', 'nds', loaded, self.cfg, 'melonDS', 'save', {},
            save_format='sav', application_dir=self.app)
        self.assertEqual(result['payload'], self.app / 'disc saves' / 'melonDS' / 'disc1.sav')
        other = self.root / 'other RetroBat'
        other.mkdir()
        cfg = other / 'retroarch.cfg'
        cfg.write_text('savefile_directory = ":/saves"\n', encoding='utf-8')
        result = core_artifact_paths(
            'melonds', 'nds', loaded, cfg, 'melonDS', 'save', {},
            save_format='sav', application_dir=other)
        self.assertEqual(result['payload'], other / 'saves' / 'disc1.sav')
        result = self.paths('melonds', 'nds', 'save', save_format='sav', session={
            'savefile_directory': str(other), 'sort_savefiles_enable': 'false'})
        self.assertEqual(result['payload'], other / 'Game (USA).sav')

    def test_failed_paired_restore_preserves_unrelated_data(self):
        paths = self.paths('mednafen_psx_hw', 'psx', 'state', slot='42')
        payload, thumbnail = paths['payload'], paths['thumbnail']
        replace_artifacts({payload: b'old state', thumbnail: b'old png'})
        shared = payload.parent / 'shared-card.mcd'
        shared.write_bytes(b'unrelated games')
        original = os.replace

        def fail_thumbnail(source, destination):
            if Path(destination) == thumbnail:
                raise PermissionError('synthetic sharing violation')
            return original(source, destination)

        with patch('romm_sync_engine.save_adapters.os.replace', side_effect=fail_thumbnail):
            with self.assertRaises(PermissionError):
                replace_artifacts({payload: b'new state', thumbnail: b'new png'}, backup=True)
        self.assertEqual(payload.read_bytes(), b'old state')
        self.assertEqual(thumbnail.read_bytes(), b'old png')
        self.assertEqual(shared.read_bytes(), b'unrelated games')
        with self.assertRaisesRegex(NotImplementedError, 'format-aware'):
            self.paths('mednafen_psx_hw', 'psx', 'save', save_format='srm')


if __name__ == '__main__':
    unittest.main()
