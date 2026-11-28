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
        self.assertEqual({runtime for _, runtime, _ in variants}, set(S.POLICIES))
        self.assertEqual(len(variants), 23)
        variants.extend([('amigacd32', 'winuae', 'cd32'), ('amigacdtv', 'winuae', 'cdtv')])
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
                     "[Storage]\ncontent_root = 'C:relative'\n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                S.storage_locations('xenia', self.config(text), r'C:\selected', windows=True)
        with self.assertRaises(NotImplementedError):
            S.storage_locations('vita3k', self.config(''), self.root)
        with self.assertRaises(FileNotFoundError):
            S.storage_locations('xemu', self.root / 'missing', self.root)


if __name__ == '__main__':
    unittest.main()
