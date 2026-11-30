"""Fixture evidence for every EMU batch-5 manifest variant, without emulators."""
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine.retrobat import RetroBatInstallation
from romm_sync_engine.retrobat_launcher import LaunchContext
from romm_sync_engine import standalone_saves as S


VARIANTS = {
    ('chihiro', 'xemu-chihiro', ''),
    ('saturn', 'ymir', ''),
    ('saturn', 'yabasanshiro', ''),
    ('switch', 'yuzu', ''),
    ('xbox', 'xemu', ''),
    ('xbox360', 'xenia', ''),
    ('xbox360', 'xenia-canary', ''),
    ('xbox360', 'xenia-edge', ''),
    ('xbox360', 'xenia-manager', 'canary'),
    ('xbox360', 'xenia-manager', 'mousehook'),
    ('xbox360', 'xenia-manager', 'netplay'),
    ('amiga500', 'winuae', ''),
    ('amiga1200', 'winuae', ''),
    ('amiga4000', 'winuae', ''),
    ('amigacd32', 'winuae', ''),
    ('amigacdtv', 'winuae', ''),
    ('x68000', 'xm6pro', ''),
    ('zxspectrum', 'zesarux', ''),
    ('zinc', 'zinc', ''),
    ('coco', 'xroar', ''),
    ('dragon32', 'xroar', ''),
    ('fmtowns', 'tsugaru', 'tsugaru'),
    ('psvita', 'vita3k', ''),
}
ALIASES = {('amigacd32', 'winuae', 'cd32'), ('amigacdtv', 'winuae', 'cdtv')}


class StandaloneSaveTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.installation = RetroBatInstallation('selected', str(self.root), '8.3.1',
                                                 '', '', {})

    def config(self, text):
        path = self.root / 'effective.cfg'
        path.write_text('\ufeff' + text.replace('\n', '\r\n'), encoding='utf-8')
        return path

    def test_every_pinned_manifest_variant_is_fail_closed(self):
        source = Path(__file__).resolve().parents[2] / 'docs/windows/sources/es_systems-8.3.1.cfg'
        variants = []
        for system in ET.parse(source).getroot().findall('system'):
            for emulator in system.findall('emulators/emulator'):
                runtime = emulator.get('name')
                if runtime in S.POLICIES:
                    for core in emulator.findall('cores/core') or [None]:
                        variants.append((system.findtext('name'), runtime,
                                         core.text if core is not None else ''))
        self.assertEqual(set(variants), VARIANTS)
        variants.extend(ALIASES)
        for system, runtime, core in variants:
            with self.subTest(system=system, runtime=runtime, core=core):
                context = LaunchContext(system, runtime, core, '', '', '', ())
                result = S.save_capabilities(self.installation, context)
                for capability in result.values():
                    self.assertIn(capability['state'], ('unknown', 'unsupported'))
                    self.assertTrue(capability['reason'])
                self.assertEqual(list(self.root.iterdir()), [])

    def test_wrong_variant_version_and_disconnection_do_not_fall_back(self):
        context = LaunchContext('amigacd32', 'winuae', 'cdtv', '', '', '', ())
        with self.assertRaisesRegex(ValueError, 'variant'):
            S.save_capabilities(self.installation, context)
        context = LaunchContext('xbox', 'xemu', '', '', '', '', ())
        other = RetroBatInstallation('other', str(self.root), '9.0', '', '', {})
        self.assertEqual(S.save_capabilities(other, context)['saves']['state'], 'unknown')
        missing = RetroBatInstallation('missing', str(self.root / 'absent'), '8.3.1', '', '', {})
        with self.assertRaises(FileNotFoundError):
            S.save_capabilities(missing, context)

    def test_xemu_overrides_unc_and_chihiro_shared_snapshot_locations(self):
        config = self.config(r"""[sys.files]
hdd_path = '..\..\saves\xbox\disk.qcow2'
eeprom_path = '\\server\share\eeprom.bin'
[chihiro.roms]
snapshot_store_path = 'D:\states\shared.qcow2'
""")
        result = S.storage_locations('xemu-chihiro', config, r'C:\RetroBat\emulators\xemu',
                                     windows=True)
        self.assertEqual(result['hdd'], r'C:\RetroBat\saves\xbox\disk.qcow2')
        self.assertEqual(result['eeprom'], r'\\server\share\eeprom.bin')
        self.assertEqual(result['snapshot_store'], r'D:\states\shared.qcow2')
        self.assertEqual(config.read_bytes()[:3], b'\xef\xbb\xbf')

    def test_xenia_variants_use_selected_config_without_inferred_defaults(self):
        for runtime in ('xenia', 'xenia-canary', 'xenia-edge', 'xenia-manager'):
            with self.subTest(runtime=runtime):
                config = self.config("[Storage]\ncontent_root = 'D:\\\\custom content'\nstorage_root = ''\n")
                result = S.storage_locations(runtime, config, r'C:\selected', windows=True)
                self.assertEqual(result, {'content': r'D:\custom content', 'storage': None})
                config = self.config('[Storage]\n')
                self.assertEqual(S.storage_locations(runtime, config, self.root),
                                 {'content': None, 'storage': None})

    def test_xenia_relative_content_requires_its_proven_storage_base(self):
        for runtime in ('xenia', 'xenia-canary', 'xenia-edge', 'xenia-manager'):
            with self.subTest(runtime=runtime):
                config = self.config("[Storage]\ncontent_root = 'games/content'\n"
                                     "storage_root = 'D:\\data'\n")
                result = S.storage_locations(runtime, config, r'C:\launch', windows=True)
                expected = r'D:\data\games\content' if runtime in ('xenia', 'xenia-canary') else None
                self.assertEqual(result, {'content': expected, 'storage': r'D:\data'})
                config = self.config("[Storage]\ncontent_root = 'games/content'\n")
                self.assertIsNone(S.storage_locations(runtime, config, r'C:\launch',
                                                     windows=True)['content'])
                config = self.config("[Storage]\nstorage_root = '../data'\n")
                result = S.storage_locations(runtime, config, r'C:\launch', windows=True)
                expected = r'C:\data\content' if runtime in ('xenia', 'xenia-canary') else None
                self.assertEqual(result, {'content': expected, 'storage': r'C:\data'})
                config = self.config("[Storage]\ncontent_root = '   '\nstorage_root = 'D:\\data'\n")
                self.assertIsNone(S.storage_locations(runtime, config, r'C:\launch',
                                                     windows=True)['content'])

    def test_config_resolution_for_every_manifest_variant_and_alias(self):
        fixtures = {
            'xemu': ("[sys.files]\nhdd_path = '../disk.qcow2'\neeprom_path = '../eeprom.bin'\n",
                     {'hdd': r'C:\disk.qcow2', 'eeprom': r'C:\eeprom.bin'}),
            'xemu-chihiro': ("[sys.files]\nhdd_path = '../disk.qcow2'\n"
                            "[chihiro.roms]\nsnapshot_store_path = '../snapshots.qcow2'\n",
                            {'hdd': r'C:\disk.qcow2', 'eeprom': None,
                             'snapshot_store': r'C:\snapshots.qcow2'}),
            'winuae': ('[WinUAE]\nStatefilePath=../states\nSaveimagePath=../images\nNVRAMPath=../nvram\n',
                       {'states': r'C:\states', 'saveimages': r'C:\images', 'nvram': r'C:\nvram'}),
            'yabasanshiro': ('[0.9.11]\nGeneral\\SaveStates=../states\nMemory\\Path=../bkram.bin\n',
                            {'states': r'C:\states', 'backup_ram': r'C:\bkram.bin'}),
            'ymir': ("[General.PathOverrides]\nBackupMemory = '../backup'\n"
                     "PersistentState = '../persist'\nSaveStates = '../states'\n"
                     "[System]\nInternalBackupRAMImagePath = 'bup-int.bin'\n"
                     "[Cartridge.BackupRAM]\nImagePath = 'bup-ext.bin'\n",
                     {'backup_memory': r'C:\backup', 'persistent_state': r'C:\persist',
                      'states': r'C:\states', 'internal_backup_ram': r'C:\launch\bup-int.bin',
                      'cartridge_backup_ram': r'C:\launch\bup-ext.bin'}),
        }
        xenia = ("[Storage]\ncontent_root = 'D:\\content'\nstorage_root = 'D:\\storage'\n",
                 {'content': r'D:\content', 'storage': r'D:\storage'})
        for runtime in ('xenia', 'xenia-canary', 'xenia-edge', 'xenia-manager'):
            fixtures[runtime] = xenia
        for system, runtime, core in VARIANTS | ALIASES:
            with self.subTest(system=system, runtime=runtime, core=core):
                if runtime in fixtures:
                    text, expected = fixtures[runtime]
                    config = self.config(text)
                    before = config.read_bytes()
                    self.assertEqual(S.storage_locations(runtime, config, r'C:\launch',
                                                         windows=True), expected)
                    self.assertEqual(config.read_bytes(), before)
                else:
                    with self.assertRaises(NotImplementedError):
                        S.storage_locations(runtime, self.config(''), r'C:\launch', windows=True)

    def test_effective_ini_overrides_and_ymir_explicit_image_base(self):
        config = self.config('[WinUAE]\nStatefilePath=..\\states\nNVRAMPath=D:\\nvram\n')
        self.assertEqual(S.storage_locations('winuae', config, r'C:\emu', windows=True),
                         {'states': r'C:\states', 'saveimages': None, 'nvram': r'D:\nvram'})
        config = self.config('[0.9.11]\nGeneral\\SaveStates=../states\nMemory\\Path=../bkram.bin\n')
        result = S.storage_locations('yabasanshiro', config, self.root)
        self.assertEqual(Path(result['backup_ram']), self.root.parent / 'bkram.bin')
        config = self.config("[General.PathOverrides]\nPersistentState = '../persist'\n"
                             "SaveStates = '../states'\n[System]\nInternalBackupRAMImagePath = 'bup-int.bin'\n")
        result = S.storage_locations('ymir', config, self.root)
        self.assertEqual(Path(result['internal_backup_ram']), self.root / 'bup-int.bin')
        self.assertIsNone(result['cartridge_backup_ram'])
        config = self.config("[System]\nInternalBackupRAMPerGame = true\n"
                             "InternalBackupRAMImagePath = 'ignored.bin'\n")
        self.assertIsNone(S.storage_locations('ymir', config, self.root)['internal_backup_ram'])

    def test_bad_or_unknown_configuration_is_explicit_and_never_written(self):
        for text in ("[Storage]\ncontent_root = 3\n", '[Storage\n',
                     "[Storage]\ncontent_root = 'C:relative'\n", 'Storage = []\n'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                S.storage_locations('xenia', self.config(text), r'C:\selected', windows=True)
        with self.assertRaises(NotImplementedError):
            S.storage_locations('vita3k', self.config(''), self.root)
        with self.assertRaises(FileNotFoundError):
            S.storage_locations('xemu', self.root / 'missing', self.root)
        with self.assertRaisesRegex(ValueError, 'boolean'):
            S.storage_locations('ymir', self.config("[System]\nInternalBackupRAMPerGame = 'yes'\n"),
                                self.root)

    def test_ini_defaults_and_path_sentinels_do_not_invent_storage(self):
        config = self.config('[DEFAULT]\nStatefilePath=D:\\unrelated\n[WinUAE]\nNVRAMPath=   \n')
        self.assertEqual(S.storage_locations('winuae', config, r'C:\launch', windows=True),
                         {'states': None, 'saveimages': None, 'nvram': None})
        config = self.config("[sys.files]\nhdd_path = 'default'\neeprom_path = '   '\n")
        self.assertEqual(S.storage_locations('xemu', config, r'C:\launch', windows=True),
                         {'hdd': r'C:\launch\default', 'eeprom': None})
        config = self.config("[General.PathOverrides]\nSaveStates = 'default'\n"
                             "[System]\nInternalBackupRAMImagePath = 'default'\n")
        result = S.storage_locations('ymir', config, r'C:\launch', windows=True)
        self.assertEqual(result['states'], r'C:\launch\default')
        self.assertEqual(result['internal_backup_ram'], r'C:\launch\default')

    def test_effective_option_paths_for_all_deepened_variants(self):
        fixtures = {
            'tsugaru': ({'-CMOS': r'..\bios\CMOS.DAT',
                         '-QUICKSTATESAVE': r'D:\states\chosen.TState'},
                        {'cmos': r'C:\bios\CMOS.DAT', 'quick_state': r'D:\states\chosen.TState'}),
            'zesarux': ({'--quicksavepath': r'\\server\share\quick',
                         '--autosnappath': r'..\states'},
                        {'quicksave_states': r'\\server\share\quick',
                         'autosave_states': r'C:\states',
                         'autosave_state': r'C:\states\zesarux_autosave.zsf'}),
            'xroar': ({'-tape-write': r'..\media\output.cas',
                       '-snap-motoroff': r'D:\states\chosen.sna'},
                      {'tape_output': r'C:\media\output.cas',
                       'motoroff_state': r'D:\states\chosen.sna'}),
        }
        for system, runtime, core in VARIANTS:
            if runtime not in fixtures:
                continue
            with self.subTest(system=system, runtime=runtime, core=core):
                options, expected = fixtures[runtime]
                original = dict(options)
                self.assertEqual(S.effective_option_locations(runtime, options, r'C:\launch',
                                                             windows=True), expected)
                self.assertEqual(options, original)
                self.assertTrue(all(value is None for value in
                                    S.effective_option_locations(runtime, {}, self.root).values()))
                self.assertEqual(list(self.root.iterdir()), [])

    def test_option_diagnostics_reject_invalid_inputs_without_argv_guessing(self):
        for runtime, option in (('tsugaru', '-QUICKSTATESAVE'),
                                ('zesarux', '--autosnappath'), ('xroar', '-snap-motoroff')):
            for value in (3, r'C:relative', 'bad\0file'):
                with self.subTest(runtime=runtime, value=value), self.assertRaises(ValueError):
                    S.effective_option_locations(runtime, {option: value}, r'C:\launch',
                                                 windows=True)
        with self.assertRaises(ValueError):
            S.effective_option_locations('tsugaru', ['-CMOS', 'file'], self.root)
        with self.assertRaisesRegex(ValueError, 'special paths'):
            S.effective_option_locations('tsugaru', {'-QUICKSTATESAVE': '${profiledir}/save.TState'},
                                         self.root)
        with self.assertRaises(NotImplementedError):
            S.effective_option_locations('zinc', {}, self.root)

    def test_xm6_disk_and_archive_delta_names_are_diagnostics_not_ownership(self):
        self.assertEqual(S.xm6_delta_location(r'D:\disks\Game.XDF', r'C:\launch', windows=True),
                         r'D:\disks\Game.dlt')
        self.assertEqual(S.xm6_delta_location('Game.2HD', self.root),
                         str(self.root / 'Game.dlt'))
        for archive in ('First.zip', 'Second.7z'):
            with self.subTest(archive=archive):
                self.assertEqual(S.xm6_delta_location(archive, self.root,
                                                     archive_member='Save Disk.XDF'),
                                 str(self.root / 'Save Disk.dlt'))
        # Matching member names are a collision, not proof of an owned artifact.
        self.assertEqual(list(self.root.iterdir()), [])
        for media, member in (('Game.zip', None), ('Game.XDF', 'Disk.XDF'),
                              ('Game.zip', '../Disk.XDF'), ('Game.zip', 'subdir/Disk.XDF'),
                              ('Game.zip', r'D:\Disk.XDF'), ('Game.zip', 'CON.XDF')):
            with self.subTest(media=media, member=member), self.assertRaises(ValueError):
                S.xm6_delta_location(media, self.root, archive_member=member)

    def test_vita_savedata_requires_effective_root_user_and_metadata_identity(self):
        self.assertEqual(S.vita_savedata_location(r'D:\vita-fs', '01', 'SHARED_SAVE', windows=True),
                         r'D:\vita-fs\ux0\user\01\savedata\SHARED_SAVE')
        self.assertEqual(S.vita_savedata_location(self.root, '00', 'SHARED_SAVE'),
                         str(self.root / 'ux0/user/00/savedata/SHARED_SAVE'))
        self.assertEqual(list(self.root.iterdir()), [])
        for user, save in (('', 'SAVE'), ('../01', 'SAVE'), ('01', '../other'),
                           ('01', 'other/title'), ('01', r'D:\save'), ('01', 'CON')):
            with self.subTest(user=user, savedata=save), self.assertRaises(ValueError):
                S.vita_savedata_location(self.root, user, save)
        with self.assertRaises(ValueError):
            S.vita_savedata_location('relative-fs', '00', 'SAVE')


if __name__ == '__main__':
    unittest.main()
