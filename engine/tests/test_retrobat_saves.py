"""Per-variant effective-config and refusal fixtures, not live Windows proof."""
from dataclasses import replace
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from link_support import make_link  # noqa: E402

from romm_sync_engine import cemu_saves, retrobat_saves as R
from romm_sync_engine.installations import InstallationProfile
from romm_sync_engine.retrobat_inventory import parse_manifest
from romm_sync_engine.save_adapters import FileSaveAdapter, SaveIdentity


# Independent transcription of all variants in briefs #150--#168.
VARIANTS = {
    'altirra': 'atari5200 atari800 xegs',
    'amiberry': 'amiga1200 amiga4000 amiga500 amigacd32 amigacdtv',
    'amigaforever': 'amiga1200 amiga4000 amiga500 amigacd32 amigacdtv',
    'applewin': 'apple2:applewin',
    'arcadeduck': 'zinc',
    'ares': ('colecovision:ColecoVision fds:FamicomDiskSystem gamegear:GameGear '
             'gb:GameBoy gba:GameBoyAdvance gbc:GameBoyColor laseractive:MegaLD,NecLD '
             'mastersystem:MasterSystem megacd:MegaCD megadrive:MegaDrive n64:Nintendo64 '
             'n64dd:Nintendo64DD nes:Famicom ngp:NeoGeoPocket ngpc:NeoGeoPocketColor '
             'pcengine:PCEngine pcenginecd:PCEngineCD satellaview:SuperFamicom '
             'sega32x:Mega32X sg1000:SG-1000 snes:SuperFamicom sufami:SuperFamicom '
             'supergrafx:SuperGrafx wswan:WonderSwan wswanc:WonderSwanColor'),
    'azahar': '3ds',
    'bigpemu': 'jaguar jaguarcd',
    'bizhawk': ('3ds:Encore apple2:AppleII atari2600:Atari2600Hawk atari7800:A78 '
               'channelf:ChannelFHawk colecovision:Coleco gamegear:SMSHawk '
               'gb:Gambatte,GBHawk,SameBoy gba:mGBA gbc:Gambatte,GBHawk,SameBoy '
               'intellivision:IntelliHawk jaguar:Jaguar jaguarcd:Jaguar lynx:Handy '
               'mastersystem:SMSHawk megadrive:Genplus-gx n64:Ares64,Mupen64Plus '
               'nds:melonDS nes:NesHawk,quickerNES ngp:NeoPop ngpc:NeoPop '
               'odyssey2:O2Hawk pcengine:HyperNyma,PCEHawk,TurboNyma '
               'pcenginecd:HyperNyma,PCEHawk,TurboNyma pcfx:PCFX psx:Nymashock,Octoshock '
               'saturn:Saturnus sega32x:PicoDrive sg1000:SMSHawk sgb:BSNES,Gambatte '
               'snes:BSNES,Faust,Snes9x supergrafx:HyperNyma,PCEHawk,TurboNyma '
               'uzebox:Uzem vectrex:VectrexHawk virtualboy:VirtualBoyee '
               'wswan:Cygne wswanc:Cygne zxspectrum:ZXHawk'),
    'blastem': 'gamegear mastersystem megacd megadrive megadrive-msu sega32x',
    'capriceforever': 'amstradcpc gx4000',
    'cemu': 'wiiu',
    'chihiro': 'chihiro',
    'chihiro-gun': 'chihiro',
    'citra': '3ds:citra-qt',
    'citron': 'switch',
    'cxbx': 'chihiro xbox',
    'daphne': 'daphne:daphne',
    'demul': ('atomiswave:atomiswave cave dreamcast:dreamcast gaelco:gaelco '
              'hikaru:hikaru naomi2:naomi naomi:naomi'),
}

UNDECLARED_CORES = {
    'ares': {'fds', 'mastersystem', 'megacd', 'megadrive', 'nes', 'sega32x', 'sg1000'},
    'bizhawk': {'mastersystem', 'megadrive', 'saturn', 'sega32x', 'sg1000'},
    'demul': {'atomiswave', 'dreamcast', 'gaelco', 'hikaru', 'naomi', 'naomi2'},
}


def expected(emulator):
    result = set()
    for variant in VARIANTS[emulator].split():
        system, separator, cores = variant.partition(':')
        for core in cores.split(',') if separator else [None]:
            result.add((system, core))
    return result


class RetroBatSaveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.profile = InstallationProfile(
            'retrobat-a', 'A', 'retrobat', 'retrobat', 'retrobat', str(self.root),
            str(self.root / 'roms'), str(self.root / 'saves'),
            str(self.root / 'states'), str(self.root / 'metadata'))
        repo = Path(__file__).resolve().parents[2]
        self.systems = parse_manifest(
            (repo / 'docs/windows/sources/es_systems-8.3.1.cfg').read_bytes(),
            require_pin=True)
        self.fixtures = json.loads(
            (Path(__file__).parent / 'fixtures/retrobat-save-configs.json').read_text())['configs']

    def config(self, emulator, text=None):
        cwd = self.root / 'emulators' / emulator
        cwd.mkdir(parents=True, exist_ok=True)
        config = cwd / 'effective.cfg'
        config.write_text(text if text is not None else self.fixtures[emulator]['text'],
                          encoding='utf-8-sig')
        return config, cwd

    def test_every_brief_variant_resolves_evidence_or_explicitly_refuses(self):
        for emulator in VARIANTS:
            actual = {(s['system'], v['core']) for s in self.systems
                      for v in s['variants'] if v['emulator'] == emulator
                      and s['scope'] == 'included'}
            missing = {(s, c) for s, c in expected(emulator)
                       if s in UNDECLARED_CORES.get(emulator, set())}
            self.assertEqual(expected(emulator) - actual, missing, emulator)
            self.assertEqual(actual - expected(emulator),
                             {(s, None) for s in UNDECLARED_CORES.get(emulator, set())},
                             emulator)
            for name, core in expected(emulator):
                with self.subTest(emulator=emulator, system=name, core=core):
                    system = next(s for s in self.systems if s['system'] == name)
                    config, cwd = self.config(emulator, self.fixtures.get(emulator, {}).get('text', ''))
                    if (name, core) in missing:
                        with self.assertRaisesRegex(ValueError, 'backend override'):
                            R.effective_roots(self.profile, system, emulator, core, config, cwd)
                        if emulator in R.ROOT_KEYS:
                            roots = R.effective_roots(self.profile, system, emulator, None, config, cwd)
                            want = {k: self.root / p for k, p in self.fixtures[emulator]['roots'].items()}
                            self.assertEqual(roots, want)
                        else:
                            with self.assertRaisesRegex(NotImplementedError, 'unknown'):
                                R.effective_roots(self.profile, system, emulator, None, config, cwd)
                    elif emulator in R.ROOT_KEYS:
                        roots = R.effective_roots(self.profile, system, emulator, core, config, cwd)
                        want = {k: self.root / p for k, p in self.fixtures[emulator]['roots'].items()}
                        self.assertEqual(roots, want)
                    else:
                        with self.assertRaisesRegex(NotImplementedError, 'unknown'):
                            R.effective_roots(self.profile, system, emulator, core, config, cwd)
                    self.assertEqual(R.storage_capability(emulator).state, 'unknown')
                    self.assertEqual(R.storage_capability(emulator, shared=True).state, 'unsupported')

    def test_generated_and_final_launch_overrides_win_over_template(self):
        config, cwd = self.config('cemu', '<content><mlc_path>custom-mlc</mlc_path></content>')
        system = next(s for s in self.systems if s['system'] == 'wiiu')
        roots = R.effective_roots(self.profile, system, 'cemu', None, config, cwd)
        self.assertEqual(roots['mlc'], cwd / 'custom-mlc')
        custom = self.root / 'another-volume'
        roots = R.effective_roots(self.profile, system, 'cemu', None, config, cwd,
                                 overrides={('mlc_path',): str(custom)})
        self.assertEqual(roots['mlc'], custom)

    def test_all_known_config_keys_accept_explicit_final_root_overrides(self):
        for system in self.systems:
            if system['scope'] != 'included':
                continue
            for variant in system['variants']:
                emulator, core = variant['emulator'], variant['core']
                if emulator not in R.ROOT_KEYS:
                    continue
                with self.subTest(emulator=emulator, system=system['system'], core=core):
                    config, cwd = self.config(emulator)
                    keys = R.ROOT_KEYS[emulator][1]
                    overrides = {key: str(self.root / 'custom' / name) for name, key in keys.items()}
                    roots = R.effective_roots(self.profile, system, emulator, core, config, cwd,
                                             overrides=overrides)
                    self.assertEqual(roots, {name: self.root / 'custom' / name for name in keys})

    def test_blastem_variables_malformed_configs_and_native_names(self):
        config, cwd = self.config('blastem')
        system = next(s for s in self.systems if s['system'] == 'megadrive')
        for value in ('$USERDATA/blastem/$ROMNAME', '$EXEDIR/saves', '%LOCALAPPDATA%/saves'):
            config.write_text(f'ui {{\n save_path {value}\n}}\n')
            with self.assertRaisesRegex(NotImplementedError, 'effective location'):
                R.effective_roots(self.profile, system, 'blastem', None, config, cwd)
        for text in ('ui {\n save_path saves\n', '}\n',
                     'ui {\n save_path a\n save_path b\n}\n'):
            config.write_text(text)
            with self.assertRaises(ValueError):
                R.effective_roots(self.profile, system, 'blastem', None, config, cwd)
        save_root, state_root = self.root / 'lock-on', self.root / 'primary'
        for device, filename in [('sram', 'save.sram'), ('i2c', 'save.eeprom'), ('nor', 'save.nor')]:
            self.assertEqual(R.blastem_save_file(save_root, device), save_root / filename)
        with self.assertRaises(NotImplementedError):
            R.blastem_save_file(save_root, 'shared-disk')
        for slot in range(10):
            self.assertEqual(R.blastem_state_file(state_root, 'genesis', slot, 'native'),
                             state_root / f'slot_{slot}.state')
            self.assertEqual(R.blastem_state_file(state_root, 'genesis', slot, 'gst'),
                             state_root / f'slot_{slot}.gst')
            self.assertEqual(R.blastem_state_file(state_root, 'sms', slot, 'gst'),
                             state_root / f'slot_{slot}.state')
        self.assertEqual(R.blastem_state_file(state_root, 'genesis', 'quick', 'native'),
                         state_root / 'quicksave.state')
        self.assertEqual(R.blastem_state_file(state_root, 'genesis', 'quick', 'gst'),
                         state_root / 'quicksave.gst')
        for slot in (-1, 10, True, '0', '../other'):
            with self.assertRaises(ValueError):
                R.blastem_state_file(state_root, 'genesis', slot, 'native')
        for native_system in ('sega32x', 'megacd', 'unknown'):
            with self.assertRaises(NotImplementedError):
                R.blastem_state_file(state_root, native_system, 0, 'native')
        with self.assertRaises(ValueError):
            R.blastem_state_file(state_root, 'sms', 0, 'unknown')

    def test_amiberry_flat_paths_preserve_native_last_assignment_and_override(self):
        config, cwd = self.config('amiberry')
        system = next(s for s in self.systems if s['system'] == 'amiga500')
        text = config.read_text(encoding='utf-8-sig')
        config.write_text(text + 'Diskfile=first.adf\nDiskfile=second.adf\n'
                          'savestate_dir=final-states\n')
        roots = R.effective_roots(self.profile, system, 'amiberry', None, config, cwd)
        self.assertEqual(roots['states'], cwd / 'final-states')
        roots = R.effective_roots(self.profile, system, 'amiberry', None, config, cwd,
                                 overrides={('savestate_dir',): str(self.root / 'uae-override')})
        self.assertEqual(roots['states'], self.root / 'uae-override')
        config.write_text(text.replace('nvram_dir=../../saves/custom/amiberry/nvram\n', ''))
        with self.assertRaises(NotImplementedError):
            R.effective_roots(self.profile, system, 'amiberry', None, config, cwd)

    def test_ares_bml_override_root_and_native_state_names(self):
        config, cwd = self.config('ares')
        system = next(s for s in self.systems if s['system'] == 'gb')
        for text in ('Paths\n  Saves\n', 'Paths\n  Saves:\n'):
            config.write_text(text)
            with self.assertRaises(NotImplementedError):
                R.effective_roots(self.profile, system, 'ares', 'GameBoy', config, cwd)
        for text, error in [(' Paths\n  Saves: root\n', ValueError),
                            ('Paths\n  Saves: a\n  Saves: b\n', ValueError),
                            ('Paths\n  Saves\n    : multiline\n', NotImplementedError),
                            ('Paths\n  Saves="/somewhere"\n', NotImplementedError)]:
            config.write_text(text)
            with self.assertRaises(error):
                R.effective_roots(self.profile, system, 'ares', 'GameBoy', config, cwd)
        root = self.root / 'custom-states'
        for slot in range(1, 10):
            self.assertEqual(R.ares_state_file(root, 'Game.rev1.gb', '[Nintendo] Game Boy', slot),
                             root / '[Nintendo] Game Boy' / f'Game.rev1.bs{slot}')
        for slot in (0, 10, True, '1', 'undo'):
            with self.assertRaises(ValueError):
                R.ares_state_file(root, 'Game.gb', '[Nintendo] Game Boy', slot)
        for game, native in [('../Game.gb', 'Game Boy'), ('Game.gb', '../other'),
                             ('.hidden', 'Game Boy'), ('Game.gb', 'CON')]:
            with self.assertRaises(ValueError):
                R.ares_state_file(root, game, native, 1)
        with self.assertRaises(ValueError):
            R.ares_state_file('relative', 'Game.gb', 'Game Boy', 1)

    def test_windows_drive_unc_relative_and_unknown_defaults(self):
        for value, want in [('..\\..\\saves\\custom', r'C:\RetroBat\saves\custom'),
                            (r'D:\Saves', r'D:\Saves'),
                            (r'\\server\share\Saves', r'\\server\share\Saves')]:
            self.assertEqual(R.configured_roots(
                'cemu', {('mlc_path',): value}, r'C:\RetroBat\emulators\cemu',
                windows=True)['mlc'], want)
        for value in ('', '%APPDATA%/cemu', '~/cemu'):
            with self.assertRaises(NotImplementedError):
                R.configured_roots('cemu', {('mlc_path',): value}, self.root)
        with self.assertRaisesRegex(ValueError, 'Drive-relative'):
            R.configured_roots('cemu', {('mlc_path',): 'D:save'}, r'C:\RetroBat', windows=True)
        with self.assertRaisesRegex(NotImplementedError, 'default'):
            R.configured_roots('azahar', {
                ('Data%20Storage', 'use_custom_storage'): 'true',
                ('Data%20Storage', 'nand_directory'): '/ignored',
                ('Data%20Storage', 'nand_directory\\default'): 'true'}, self.root)

    def test_qt_storage_enable_defaults_and_path_encoding(self):
        for emulator, core in [('azahar', None), ('citra', 'citra-qt')]:
            config, cwd = self.config(emulator)
            system = next(s for s in self.systems if s['system'] == '3ds')
            original = config.read_text(encoding='utf-8-sig')
            for text in (original.replace('use_custom_storage=true', 'use_custom_storage=false'),
                         original.replace('use_custom_storage\\default=false',
                                          'use_custom_storage\\default=true'),
                         original.replace('use_custom_storage=true\n', '')):
                with self.subTest(emulator=emulator, config=text):
                    config.write_text(text)
                    with self.assertRaisesRegex(NotImplementedError, 'custom storage'):
                        R.effective_roots(self.profile, system, emulator, core, config, cwd)
            config.write_text(original)
            self.assertEqual(R.effective_roots(
                self.profile, system, emulator, core, config, cwd),
                {k: self.root / p for k, p in self.fixtures[emulator]['roots'].items()})
            config.write_text('[Data%20Storage]\nuse_custom_storage=true\n'
                              'nand_directory="../../saves/3ds/Folder, A/nand"\n'
                              'sdmc_directory="../../saves/3ds/Folder, A/sdmc"\n')
            roots = R.effective_roots(self.profile, system, emulator, core, config, cwd)
            self.assertEqual(roots['nand'], self.root / 'saves/3ds/Folder, A/nand')
            config.write_text('[Data%20Storage]\nuse_custom_storage=true\n'
                              'nand_directory=" leading-name"\nsdmc_directory=sdmc\n')
            roots = R.effective_roots(self.profile, system, emulator, core, config, cwd)
            self.assertEqual(roots['nand'], cwd / ' leading-name')
            config.write_text('[Data%20Storage]\nuse_custom_storage=true\n'
                              'nand_directory=C:\\new\\nand\nsdmc_directory=sdmc\n')
            with self.assertRaisesRegex(NotImplementedError, 'escape'):
                R.effective_roots(self.profile, system, emulator, core, config, cwd)

    def test_wrong_variant_disconnected_config_and_non_directory_are_refused(self):
        config, cwd = self.config('cemu')
        system = next(s for s in self.systems if s['system'] == 'wiiu')
        with self.assertRaises(ValueError):
            R.effective_roots(self.profile, system, 'cemu', 'invented', config, cwd)
        with tempfile.TemporaryDirectory() as other:
            outside = Path(other) / 'settings.xml'
            outside.write_text('<content/>')
            with self.assertRaisesRegex(ValueError, 'selected installation'):
                R.effective_roots(self.profile, system, 'cemu', None, outside, cwd)
        self.root.joinpath('occupied').write_bytes(b'not a directory')
        with self.assertRaisesRegex(ValueError, 'not a directory'):
            R.effective_roots(self.profile, system, 'cemu', None, config, cwd,
                             overrides={('mlc_path',): str(self.root / 'occupied')})
        with self.assertRaises(FileNotFoundError):
            R.effective_roots(replace(self.profile, root=str(self.root / 'missing')),
                              system, 'cemu', None, config, cwd)
        config.write_text('<broken')
        with self.assertRaises(ET.ParseError):
            R.effective_roots(self.profile, system, 'cemu', None, config, cwd)

    def adapter(self, *, account=0x80000002, title='0005000010198f00', writing=lambda: False):
        identity = SaveIdentity(12, 'Game (USA)/Disc 1.wua', self.profile.id,
                                'cemu', '2.6', 'cemu', '2.6', 'save', 'account',
                                f'cemu-account-v1:{title}', 'windows')
        config, cwd = self.config('cemu')
        system = next(s for s in self.systems if s['system'] == 'wiiu')
        mlc = R.effective_roots(self.profile, system, 'cemu', None, config, cwd)['mlc']
        return R.CemuSaveAdapter(self.profile, identity, mlc, title, account, writing)

    def put(self, path, data=b'progress'):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def test_cemu_round_trip_maps_selected_account_preserves_other_games_and_backups(self):
        source = self.adapter()
        self.put(source.unit['account'] / 'progress.bin')
        self.put(source.unit['common'] / 'shared.bin', b'common')
        self.put(source.unit['meta'] / 'meta.xml', b'metadata')
        self.put(cemu_saves.unit(source.mlc, source.title_id, 0x80000003)['account'] / 'other.bin',
                 b'other account')
        other_game = cemu_saves.unit(source.mlc, '0005000010000001', 0x80000002)['account'] / 'data'
        self.put(other_game, b'other game')
        archive = self.root / 'envelope.zip'
        source.pack(archive)
        target = self.adapter(account=0x80000004)
        self.put(target.unit['account'] / 'old.bin', b'old')
        target.restore(archive)
        self.assertEqual((target.unit['account'] / 'progress.bin').read_bytes(), b'progress')
        self.assertFalse((target.unit['account'] / 'old.bin').exists())
        self.assertEqual(other_game.read_bytes(), b'other game')
        self.assertEqual((cemu_saves.unit(source.mlc, source.title_id, 0x80000003)['account']
                          / 'other.bin').read_bytes(), b'other account')
        backups = list(target.unit['account'].parent.glob('.80000004.backup-*'))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / 'old.bin').read_bytes(), b'old')
        self.assertEqual(target.discover(), target.identity)
        with zipfile.ZipFile(io.BytesIO(FileSaveAdapter.read(archive).payload)) as payload:
            self.assertNotIn('10198f00/user/80000003/other.bin', payload.namelist())

    def test_cemu_metadata_alone_is_not_progress_and_shared_mlc_is_not_a_file_save(self):
        adapter = self.adapter()
        self.put(adapter.unit['meta'] / 'meta.xml')
        self.assertIsNone(adapter.discover())
        with self.assertRaises(FileNotFoundError):
            adapter.pack(self.root / 'save.zip')
        with self.assertRaisesRegex(ValueError, 'Shared'):
            FileSaveAdapter(adapter.identity, adapter.mlc, lambda: False)

    def test_cemu_two_explicit_installations_do_not_share_equal_filenames(self):
        source = self.adapter()
        self.put(source.unit['account'] / 'data', b'installation A')
        archive = self.root / 'save.zip'
        source.pack(archive)
        root_b = self.root / 'retrobat-b'
        root_b.mkdir()
        profile_b = replace(self.profile, id='retrobat-b', root=str(root_b),
                            roms=str(root_b / 'roms'), saves=str(root_b / 'saves'),
                            states=str(root_b / 'states'), metadata=str(root_b / 'metadata'))
        target = R.CemuSaveAdapter(
            profile_b, replace(source.identity, installation_id=profile_b.id),
            root_b / 'mlc01', source.title_id, 0x80000005, lambda: False)
        target.restore(archive)
        (target.unit['account'] / 'data').write_bytes(b'installation B')
        self.assertEqual((source.unit['account'] / 'data').read_bytes(), b'installation A')
        self.assertEqual(FileSaveAdapter.read(archive).identity.installation_id, self.profile.id)
        disconnected = replace(profile_b, root=str(root_b / 'missing'))
        target.profile = disconnected
        with self.assertRaises(FileNotFoundError):
            target.restore(archive)

    def test_cemu_running_writer_and_symlink_are_refused(self):
        adapter = self.adapter()
        self.put(adapter.unit['account'] / 'data')
        archive = self.root / 'save.zip'
        adapter.pack(archive)
        running = self.adapter(writing=lambda: True)
        for operation in (running.discover, lambda: running.pack(self.root / 'busy.zip'),
                          lambda: running.restore(archive)):
            with self.assertRaisesRegex(RuntimeError, 'running'):
                operation()
        link = adapter.unit['account'] / 'link'
        make_link(self, link, self.root / 'unrelated')
        for operation in (adapter.discover, lambda: adapter.pack(self.root / 'link.zip'),
                          lambda: adapter.restore(archive)):
            with self.assertRaisesRegex(ValueError, 'symlink'):
                operation()

    def test_cemu_failed_write_restores_local_progress(self):
        adapter = self.adapter()
        save = adapter.unit['account'] / 'data'
        self.put(save, b'uploaded')
        archive = self.root / 'save.zip'
        adapter.pack(archive)
        save.write_bytes(b'local')
        import os
        original = os.replace

        def denied(src, dest):
            if Path(src).name.startswith('.ludo-save-'):
                raise PermissionError('sharing violation')
            return original(src, dest)

        with patch('romm_sync_engine.save_adapters.os.replace', side_effect=denied):
            with self.assertRaises(PermissionError):
                adapter.restore(archive)
        self.assertEqual(save.read_bytes(), b'local')

    def test_cemu_link_above_mlc_cannot_redirect_restore_to_shared_storage(self):
        source = self.adapter()
        self.put(source.unit['account'] / 'data', b'uploaded')
        archive = self.root / 'save.zip'
        source.pack(archive)
        shared = self.root / 'shared'
        shared.mkdir()
        alias = self.root / 'redirect'
        make_link(self, alias, shared, directory=True)
        target = R.CemuSaveAdapter(
            self.profile, source.identity, alias / 'mlc01',
            source.title_id, source.account, lambda: False)
        unrelated = cemu_saves.unit(
            shared / 'mlc01', source.title_id, source.account)['account'] / 'data'
        self.put(unrelated, b'unrelated')
        for operation in (target.discover, lambda: target.pack(self.root / 'redirect.zip'),
                          lambda: target.restore(archive)):
            with self.assertRaisesRegex(ValueError, 'symlink'):
                operation()
        self.assertEqual(unrelated.read_bytes(), b'unrelated')

    def test_cemu_identity_versions_title_and_unowned_payload_are_refused(self):
        adapter = self.adapter()
        self.put(adapter.unit['account'] / 'data')
        archive = self.root / 'save.zip'
        adapter.pack(archive)
        artifact = FileSaveAdapter.read(archive)
        for field, value in [('runtime_version', '2.5'), ('core_version', '2.5'),
                             ('member', 'Game (Europe).wua'), ('os', 'linux'),
                             ('format', 'cemu-account-v1:0005000010000001')]:
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    adapter.compatibility(replace(artifact, identity=replace(artifact.identity, **{field: value})))
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, 'w') as z:
            z.writestr('10000001/user/80000001/data', b'wrong game')
        data = payload.getvalue()
        with zipfile.ZipFile(archive, 'w') as z:
            from dataclasses import asdict
            z.writestr('identity.json', json.dumps({
                'schema': 1, 'identity': asdict(adapter.identity),
                'sha256': hashlib.sha256(data).hexdigest()}))
            z.writestr('payload', data)
        with self.assertRaisesRegex(ValueError, 'Unowned'):
            adapter.restore(archive)

    def test_cemu_constructor_rejects_unverified_identity_and_invalid_ids(self):
        adapter = self.adapter()
        for title, account in [('0005000e10198f00', 0x80000001),
                               ('../../bad', 0x80000001),
                               ('0005000010198f00', 1),
                               ('0005000010198f00', True)]:
            with self.assertRaises(ValueError):
                R.CemuSaveAdapter(self.profile, adapter.identity, adapter.mlc,
                                  title, account, lambda: False)
        with self.assertRaises(ValueError):
            R.CemuSaveAdapter(self.profile, replace(adapter.identity, kind='state'),
                              adapter.mlc, adapter.title_id, adapter.account, lambda: False)


if __name__ == '__main__':
    unittest.main()
