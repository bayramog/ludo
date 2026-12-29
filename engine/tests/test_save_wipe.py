"""Logging out with "delete downloads and saves": what goes, and what must stay.

Run with `python3 engine/tests/test_save_wipe.py`. Everything happens in a
throwaway home; each test puts another game's save beside the deleted one.
"""
import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from romm_sync_engine import (cemu_saves, emulator_saves, profiles,  # noqa: E402
                              ps2_memcard, ps3_games, retrodeck_vita3k, ryujinx, save_wipe,
                              shadps4, sigil_saves, sync_core, xbox_saves, xenia)
from romm_sync_engine.sync_core import AutoSyncManager, RetroArchInterface  # noqa: E402
import test_ps2_memcard as ps2  # noqa: E402
import test_ps4_saves as ps4  # noqa: E402
import test_vita_saves as vita  # noqa: E402
import test_wii_saves as wii  # noqa: E402
import test_xbox_saves as xbox  # noqa: E402


def write(path, data=b'x'):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = home = Path(tmp.name)
        env = {k: v for k, v in os.environ.items()
               if not k.startswith('XDG_') and k != 'EDEN_DATA_DIR'}
        self.eden = home / '.local/share/eden'
        self.drives = []
        for p in (patch.dict(os.environ, {**env, 'HOME': tmp.name}, clear=True),
                  patch.object(sync_core, 'cache_dir', return_value=home / 'cache'),
                  patch.object(sync_core, 'find_standalone_executable', return_value=''),
                  patch.object(emulator_saves, 'EDEN_DATA_DIRS', (str(self.eden),)),
                  patch.object(emulator_saves, 'eden_is_running', return_value=False),
                  patch.object(emulator_saves, 'ryujinx_is_running', return_value=False),
                  patch.object(emulator_saves, 'ryujinx_active', return_value=False),
                  patch.object(emulator_saves, 'cemu_is_running', return_value=False),
                  patch.object(xbox_saves, 'is_running', return_value=False),
                  patch.object(xbox_saves, 'standalone_hdds', side_effect=lambda *a: self.drives),
                  patch.object(ps3_games, 'is_running', return_value=False),
                  patch.object(xenia, 'is_running', return_value=False),
                  patch.object(retrodeck_vita3k, 'is_running', return_value=False),
                  patch.object(retrodeck_vita3k, 'data_dir', return_value=home / 'rd-vita'),
                  patch.object(shadps4, 'is_running', return_value=False),
                  patch.object(profiles, 'profiles_in_use', return_value=False),
                  patch.object(ryujinx.switch_emulators, 'executable', return_value='')):
            p.start()
            self.addCleanup(p.stop)
        self.saves, self.system = home / 'saves', home / 'system'
        self.saves.mkdir()
        self.system.mkdir()
        ra = self.ra = RetroArchInterface.__new__(RetroArchInterface)
        ra.settings = type('S', (), {'get': lambda _, s, k, d='': d})()
        ra.save_dirs = {'saves': str(self.saves)}
        ra.bios_manager = type('B', (), {'system_dir': self.system})()
        ra.get_available_cores = lambda: {'rpcs3': 'x'}
        ra.rpcs3_drive = lambda: (None, False)
        ra.get_save_subdir_mode = lambda kind: 'core'
        ra.find_retroarch_config_dir = lambda: home / 'ra'
        ra.get_retroarch_config_setting = lambda key, default='': default
        ra._retrodeck_core_map_cache = {}
        self.games = []
        m = self.m = AutoSyncManager.__new__(AutoSyncManager)
        m.retroarch, m.settings = ra, ra.settings
        m.get_games = lambda: self.games
        m.log = lambda *a, **k: None
        m.is_retroarch_running = lambda: False
        m._ppsspp_standalone_running = lambda: False
        m._pcsx2_running = lambda: ''
        m._tile_index = m._title_id_index = None

    def have(self, platform, path, target=None, downloaded=True, **more):
        self.games.append({
            'rom_id': len(self.games) + 1, 'platform_slug': platform, 'name': Path(path).stem,
            'is_downloaded': downloaded, 'local_path': str(path) if downloaded else None,
            'file_name': Path(path).name, 'romm_data': {'save_target': target} if target else {},
            **more})
        return self.games[-1]

    def wipe(self):
        return save_wipe.wipe(self.m)

    def after(self, gone, stay, want=(1, [])):
        for p in (*gone, *stay):
            self.assertTrue(p.exists(), f'{p} was never there')
        self.assertEqual(self.wipe(), want)
        self.assertEqual([p for p in gone if p.exists()], [])
        self.assertEqual([p for p in stay if not p.exists()], [])


class Folders(Base):
    def test_psp(self):
        self.have('psp', write(self.home / 'roms/A.iso'), 'ULUS10041')
        self.have('psp', self.home / 'roms/B.iso', 'ULUS10336', downloaded=False)
        for folder in (self.saves / 'PPSSPP', self.home / '.config/ppsspp'):
            for name in ('ULUS10041DATA', 'ULUS10041S1', 'ULUS10336DATA', 'ULUS99999'):
                write(folder / 'PSP/SAVEDATA' / name / 'PARAM.SFO', b'SAVEDATA_PARAMS')
        base = self.saves / 'PPSSPP/PSP/SAVEDATA'
        with patch.object(AutoSyncManager, '_psp_standalone_savedata_dirs',
                          lambda _: [self.home / '.config/ppsspp/PSP/SAVEDATA']):
            self.after([base / 'ULUS10041DATA', base / 'ULUS10041S1',
                        self.home / '.config/ppsspp/PSP/SAVEDATA/ULUS10041DATA'],
                       [base / 'ULUS10336DATA', base / 'ULUS99999'], (2, []))

    def test_psp_installed_data_is_no_save(self):
        self.have('psp', write(self.home / 'roms/A.iso'), 'ULUS10041')
        self.after([], [write(self.saves / 'PPSSPP/PSP/SAVEDATA/ULUS10041INST/PARAM.SFO')], (0, []))

    def test_a_link_is_left_and_named(self):
        self.have('psp', write(self.home / 'roms/A.iso'), 'ULUS10041')
        real = write(self.home / 'elsewhere/f')
        link = self.saves / 'PPSSPP/PSP/SAVEDATA/ULUS10041S1'
        link.parent.mkdir(parents=True)
        link.symlink_to(real.parent)
        self.after([], [real, link], (0, ['ULUS10041S1']))

    def test_a_game_whose_id_is_unknown_deletes_nothing(self):
        for platform in save_wipe._Wipe.PLATFORMS:
            self.have(platform, write(self.home / f'roms/{platform}/Odd.bin'))
        kept = [write(p) for p in (
            self.saves / 'PPSSPP/PSP/SAVEDATA/ULUS10336DATA/f',
            self.saves / 'Azahar/sdmc/Nintendo 3DS' / ('0' * 32) / ('0' * 32)
            / 'title/00040000/00033500/data/f',
            self.saves / 'dolphin-emu/User/Wii/title/00010000/52534245/data/f',
            self.system / 'rpcs3/dev_hdd0/home/00000001/savedata/BLUS1/f',
            self.saves / 'vita3k/ux0/user/00/savedata/PCSE00001/f',
            self.home / '.var/app/net.shadps4.shadPS4/data/shadPS4/home/1000/savedata/CUSA1/f',
            self.saves / 'Cemu/mlc01/usr/save/00050000/10198f00/user/80000001/f',
            self.eden / 'nand/user/save/0000000000000000' / ('A' * 32) / '0100152000022000/f')]
        self.after([], kept, (0, []))

    def test_3ds(self):
        self.have('3ds', write(self.home / 'roms/A.3ds'), '0004000000033500')
        card = (self.saves / 'Azahar/sdmc/Nintendo 3DS' / ('0' * 32) / ('0' * 32))
        mine = write(card / 'title/00040000/00033500/data/00000001/main').parents[1]
        extra = write(card / 'extdata/00000000/00000335/user/x').parents[1]
        other = write(card / 'title/00040000/00055D00/data/00000001/main')
        app = write(card / 'title/00040000/00033500/content/0.app')
        self.after([mine, extra], [other, app])

    def test_ps4(self):
        ps4.game(self.home / 'roms/ps4/G')
        self.have('ps4', self.home / 'roms/ps4/G')
        root = self.home / '.var/app/net.shadps4.shadPS4/data/shadPS4/home/1000/savedata'
        core = shadps4.core_data_dir(self.system) / 'home/1000/savedata'
        for base in (root, core):
            for name in (ps4.TITLE, 'CUSA99999'):
                ps4.save(base / name, ps4.WORLD)
        ps4.save(root / f'{ps4.TITLE}.ludo-old', ps4.WORLD)
        self.after([root / ps4.TITLE, root / f'{ps4.TITLE}.ludo-old', core / ps4.TITLE],
                   [root / 'CUSA99999', core / 'CUSA99999'], (2, []))

    def test_ps4_from_its_launcher(self):
        ps4.game(self.home / 'roms/ps4/G')
        self.have('ps4', self.home / 'roms/ps4/G')
        root = self.home / '.local/share/shadPS4/home/1000/savedata'
        for name in (ps4.TITLE, 'CUSA99999'):
            ps4.save(root / name, ps4.WORLD)
        with patch.object(sync_core, 'find_standalone_executable', return_value='/v/Shadps4-sdl.AppImage'):
            self.after([root / ps4.TITLE], [root / 'CUSA99999'])

    def test_xbox_360(self):
        self.have('xbox360', write(self.home / 'roms/A.iso'), '4541086A')
        content = self.home / '.local/share/Xenia/content/E03000000B00CAFE'
        mine = write(content / '4541086A/00000001/save/f').parents[2]
        head = write(content / '4541086A/Headers/00000001/save.header')
        other = write(content / '4E4D0001/00000001/save/f')
        profile = write(content / 'FFFE07D1/00010000/E03000000B00CAFE/Account')
        with patch.object(xenia, 'data_dir', return_value=self.home / '.local/share/Xenia'):
            self.after([mine / '00000001', head], [other, profile])


@unittest.skipUnless(sigil_saves.available(), 'sigil library not loaded')
class ReadFromTheGame(Base):
    def test_wii(self):
        self.have('wii', wii.wii_disc(self.home / 'roms/A.iso'))
        title = self.saves / 'dolphin-emu/User/Wii/title'
        mine = write(title / '00010000/52534245/data/banner.bin').parent
        self.after([mine], [write(title / '00010000/524d4345/data/banner.bin'),
                            write(title / '00000001/00000002/data/setting.txt')])

    def test_ps3(self):
        root = self.home / 'roms/ps3/G'
        write(root / 'PS3_GAME/PARAM.SFO', vita.ps3.param_sfo(
            TITLE_ID='BLUS30270', TITLE='Game', CATEGORY='DG'))
        write(root / 'PS3_GAME/USRDIR/EBOOT.BIN')
        self.have('ps3', root)
        saves = self.system / 'rpcs3/dev_hdd0/home/00000001/savedata'
        for name in ('BLUS30270-A', 'BLUS30270-B', 'BLUS30999-A'):
            write(saves / name / 'PARAM.SFO', vita.ps3.param_sfo(
                TITLE='Game' if '270' in name else 'Else', CATEGORY='SD'))
            write(saves / name / 'DATA')
        self.after([saves / 'BLUS30270-A', saves / 'BLUS30270-B'], [saves / 'BLUS30999-A'])

    def test_vita(self):
        vita.package(self.home / 'roms/A.zip')
        self.have('psvita', self.home / 'roms/A.zip')
        core = vita.savedata(self.saves)
        deck = self.home / 'rd-vita/ux0/user/00/savedata'
        for base in (core, deck):
            write(base / vita.GAME / 'f')
            write(base / 'PCSE99999/f')
        self.after([core / vita.GAME, deck / vita.GAME],
                   [core / 'PCSE99999', deck / 'PCSE99999'], (2, []))

    def test_xbox_drive_keeps_other_games_and_game_data(self):
        self.have('xbox', xbox.xbe(self.home / 'roms/default.xbe', xbox.GAME))
        image = xbox.drive(self.home / 'xemu/hdd.img')
        self.drives = [image]
        mine = {'SAVE1/SaveMeta.xbx': b'n', 'SAVE1/data.bin': b'd' * 40000}
        xbox.put(image, xbox.GAME, xbox.unit(xbox.GAME, mine))
        xbox.put(image, xbox.OTHER, xbox.unit(xbox.OTHER, mine))
        other = xbox.files(image, xbox.OTHER)
        self.assertIn('SAVE1/data.bin', xbox.files(image, xbox.GAME))
        self.assertEqual(self.wipe(), (1, []))
        self.assertEqual(xbox.files(image, xbox.GAME), xbox.ICONS)
        self.assertEqual(xbox.files(image, xbox.OTHER), other)
        self.assertEqual(self.wipe(), (0, []))      # nothing left to delete

    def test_xbox_save_without_icons(self):
        self.have('xbox', xbox.xbe(self.home / 'roms/default.xbe', xbox.GAME))
        self.drives = [xbox.drive(self.home / 'xemu/hdd.img')]
        xbox.put(self.drives[0], xbox.GAME,
                 xbox.unit(xbox.GAME, {'SAVE1/data.bin': b'd'}, icons=False))
        self.assertEqual(self.wipe(), (1, []))
        self.assertNotIn('SAVE1/data.bin', xbox.files(self.drives[0], xbox.GAME))

    def test_an_unreadable_xbox_drive_is_named(self):
        self.have('xbox', xbox.xbe(self.home / 'roms/default.xbe', xbox.GAME))
        self.drives = [write(self.home / 'xemu/hdd.img', b'not a drive' * 999)]
        before = self.drives[0].read_bytes()
        self.assertEqual(self.wipe(), (0, ['xemu (hdd.img)']))
        self.assertEqual(self.drives[0].read_bytes(), before)

    def test_xbox_folder_drive(self):
        self.have('xbox', xbox.xbe(self.home / 'roms/default.xbe', xbox.GAME))
        udata = self.saves / 'hakuX-lr/hdd/Partition1/UDATA'
        mine = write(udata / xbox.GAME / 'SAVE1/data.bin').parents[1]
        self.after([mine], [write(udata / xbox.OTHER / 'SAVE1/data.bin')])


class WiiU(Base):
    TITLE = '0005000010198F00'

    def setUp(self):
        super().setUp()
        self.have('wiiu', write(self.home / 'roms/A.wua'), self.TITLE)
        self.flat = self.home / '.var/app/info.cemu.Cemu/data/Cemu/mlc01'
        self.core = self.saves / 'Cemu/mlc01'
        for mlc in (self.flat, self.core):
            cemu_saves.ensure_default_account(mlc)

    def user(self, mlc, low='10198f00'):
        return mlc / 'usr/save/00050000' / low / 'user'

    def test_the_account_s_save_and_the_shared_one(self):
        gone, stay = [], []
        for mlc in (self.flat, self.core):
            gone += [write(self.user(mlc) / d / 'f') for d in ('80000001', 'common')]
            stay.append(write(self.user(mlc, '10101c00') / '80000001/f'))
        self.after(gone, stay, (2, []))

    def test_another_account_keeps_its_save_and_the_shared_one(self):
        mine = write(self.user(self.flat) / '80000001/f')
        self.after([mine], [write(self.user(self.flat) / d / 'f')
                            for d in ('80000002', 'common')])


class Switch(Base):
    GAME, OTHER = '0100152000022000', '0100000000010000'

    def setUp(self):
        super().setUp()
        self.have('switch', write(self.home / 'roms/A.nsp'), self.GAME)

    def test_eden(self):
        root = self.eden / 'nand/user/save/0000000000000000' / ('A' * 32)
        self.after([write(root / self.GAME / 'f')], [write(root / self.OTHER / 'f')])

    def ryujinx(self, number, title, user=ryujinx.DEFAULT_USER, kind=1):
        root = self.home / '.config/Ryujinx/bis/user/save' / f'{number:016x}'
        extra = bytearray(0x200)
        struct.pack_into('<QQQ', extra, 0, int(title, 16), int(user[:16], 16), int(user[16:], 16))
        extra[0x20] = kind
        write(root / 'ExtraData0', bytes(extra))
        for part in '01':
            write(root / part / 'sub/save.dat')
        return root

    def test_ryujinx_keeps_its_index(self):
        write(self.home / '.config/Ryujinx/system/Profiles.json', json.dumps({
            'profiles': [{'user_id': ryujinx.DEFAULT_USER, 'name': 'a', 'image': 'x'}],
            'last_opened': ryujinx.DEFAULT_USER}).encode())
        mine = self.ryujinx(1, self.GAME)
        shared = self.ryujinx(2, self.GAME, '0' * 32, 3)
        other, theirs = self.ryujinx(3, self.OTHER), self.ryujinx(4, self.GAME, 'ab' * 16)
        with patch.object(profiles, 'profiles_in_use', return_value=True), \
                patch.object(profiles, 'eden_user', return_value={'error': 'x'}), \
                patch.object(profiles, 'ryujinx_user',
                             return_value={'user_id': ryujinx.DEFAULT_USER}):
            self.after([mine / '0/sub', mine / '1'],
                       [mine / '0', mine / 'ExtraData0', shared / '0/sub/save.dat',
                        other / '0/sub/save.dat', theirs / '0/sub/save.dat'], (2, []))


class Cards(Base):
    def card(self, path):
        return write(path, ps2.Builder().card({
            'BASLUS-20152SYS': {'data': b'mine'}, 'BASLUS-20152AC04': {'data': b'mine2'},
            'BESLES-50000DATA': {'data': b'other game'}}))

    def names(self, path):
        return sorted(f.name for f in ps2_memcard.Card.open(path).folders())

    def test_ps2_takes_only_the_game_off_the_card(self):
        self.have('ps2', write(self.home / 'roms/A.iso'), 'SLUS-20152')
        core = self.card(self.system / 'pcsx2/memcards/Mcd001.ps2')
        alone = self.card(self.home / '.config/PCSX2/memcards/Mcd001.ps2')
        copies = [self.card(alone.with_name(alone.name + end))
                  for end in ('.backup', '.local-20261227-101010')]
        odd = write(self.home / '.config/PCSX2/memcards/Odd.ps2', b'nonsense' * 99)
        self.assertEqual(self.wipe(), (4, ['PS2 (Odd.ps2)']))
        for path in (core, alone, *copies):
            self.assertEqual(self.names(path), ['BESLES-50000DATA'])
            self.assertEqual(ps2.contents(path)['BESLES-50000DATA'], {'data': b'other game'})
        self.assertEqual(odd.read_bytes(), b'nonsense' * 99)

    def test_ps2_a_part_of_an_id_is_no_id(self):
        path = self.card(self.home / 'c.ps2')
        before = path.read_bytes()
        self.assertEqual(ps2_memcard.delete_saves(path, ['', 'SLUS', 'SLUS-2']), 0)
        self.assertEqual(path.read_bytes(), before)

    def test_dreamcast_shared_card_stays_and_is_named(self):
        self.have('dc', write(self.home / 'roms/A.gdi'), 'x')
        empty = write(self.system / 'dc/vmu_save_A2.bin', bytes(0x20000))
        used = bytearray(0x20000)
        used[241 * 512] = 0x33
        full = write(self.system / 'dc/vmu_save_A1.bin', bytes(used))
        self.after([], [empty, full], (0, ['Dreamcast (vmu_save_A1.bin)']))


class Whole(Base):
    def test_other_versions_on_disk_count(self):
        a = write(self.home / 'roms/A.iso')
        b = write(self.home / 'roms/B.iso')
        self.have('psp', a, 'ULUS10041',
                  _sibling_files=[{'id': 99, 'save_target': 'ULES00151'}],
                  _variant_downloads={'99': {'local_path': str(b)}})
        base = self.saves / 'PPSSPP/PSP/SAVEDATA'
        self.after([write(base / 'ULUS10041DATA/f'), write(base / 'ULES00151DATA/f')],
                   [write(base / 'ULUS10336DATA/f')], (2, []))

    def test_one_failure_does_not_stop_the_others(self):
        self.have('psp', write(self.home / 'roms/A.iso'), 'ULUS10041')
        ps4.game(self.home / 'roms/ps4/G')
        self.have('ps4', self.home / 'roms/ps4/G')
        root = self.home / '.var/app/net.shadps4.shadPS4/data/shadPS4/home/1000/savedata'
        ps4.save(root / ps4.TITLE, ps4.WORLD)
        with patch.object(AutoSyncManager, '_psp_savedata_dirs', side_effect=OSError('x')):
            self.after([root / ps4.TITLE], [], (1, ['A']))

    def test_busy(self):
        self.assertEqual(save_wipe.busy(self.m), '')
        self.m._pcsx2_running = lambda: 'ARMSX2'
        self.assertEqual(save_wipe.busy(self.m), 'ARMSX2')
        with patch.object(shadps4, 'is_running', return_value=True):
            self.assertEqual(save_wipe.busy(self.m), 'shadPS4')
        self.m.is_retroarch_running = lambda: True
        self.assertEqual(save_wipe.busy(self.m), 'RetroArch')


if __name__ == '__main__':
    unittest.main()
