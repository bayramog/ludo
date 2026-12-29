"""Standalone Dolphin for GameCube and Wii: when it is used, what it is started
with, and that it plays from the save folder Ludo syncs.

Run with `python3 engine/tests/test_dolphin_standalone.py`.
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from romm_sync_engine import (dolphin_standalone as dol, emulator_saves,  # noqa: E402
                              proc_watch, sync_core, title_ids)
import test_pcsx2_standalone as ps2  # noqa: E402
import test_rpcs3_standalone as r3  # noqa: E402

check, touch, FAILURES = ps2.check, ps2.touch, ps2.FAILED
PIN = 'standalone:dolphin'
IDS = {'mario.iso': 'GP7P01', 'kirby.rvz': 'GKYE01', 'spider.wbfs': '00010000/53413850',
       'disc1.iso': 'GXXE01'}


def gci(code, name='SAVE', body=b'x'):
    head = code.encode() + b'01' + b'\xff\0' + name.encode().ljust(32, b'\0')
    return head.ljust(0x40, b'\0') + body


def setup(tmp, pins, mode='content', exe='/opt/retroarch', dolphin='flatpak:' + dol.FLATPAK_ID):
    home = r3.home_in(tmp)
    ra = r3.interface(exe, {('CoreOverrides', k): v for k, v in pins.items()}, cores=('dolphin',))
    ra.save_dirs = {'saves': tmp / 'saves'}
    ra.get_save_subdir_mode = lambda kind='saves': mode
    sync_core.find_standalone_executable = \
        lambda key, spec, settings=None: dolphin if key == 'dolphin' else ''
    sync_core.cache_dir = lambda: tmp / 'cache'
    title_ids.identify = lambda p, platform=None, prod_keys=None: (
        {'save_id': IDS[Path(p).name]} if Path(p).name in IDS else None)
    return ra, home


def options(cmd):
    return dict(cmd[i + 1].split('=', 1) for i, a in enumerate(cmd) if a == '-C')


def test_consoles():
    for name, slug, want in (('Nintendo GameCube', 'ngc', 'gamecube'), ('Wii', 'wii', 'wii'),
                             (None, 'gc', 'gamecube'), ('Nintendo Wii', None, 'wii'),
                             ('Wii U', 'wiiu', ''), ('Nintendo Wii U', None, ''),
                             ('Wii U', 'wii-u', ''), ('WiiU', None, ''), ('Switch', 'switch', '')):
        check(f'console of {name!r} {slug!r}', dol.console(name, slug), want)


def test_file_manager():
    check("KDE's file manager is no emulator", proc_watch.classify_comm('dolphin'), '?')
    check('Dolphin is', proc_watch.classify_comm('dolphin-emu'), 'dolphin')
    check("its flatpak's script is not", proc_watch.classify_comm('dolphin-emu-wra'), '?')
    check('no plain name looked for', 'dolphin' in dol.SPEC['binaries'], False)


def test_pinned_by_console(tmp):
    ra, _ = setup(tmp, {'ngc': PIN})
    check('GameCube on Dolphin', ra.standalone_emulator_status('GameCube', 'ngc').get('key'), 'dolphin')
    check('Wii still on the core', ra.standalone_emulator_status('Wii', 'wii'), {})
    row = next(e for e in ra.standalone_emulators_status() if e['key'] == 'dolphin')
    check('only GameCube is its own', (row['active'], row['platforms']), (True, ['gamecube', 'ngc']))
    ra, _ = setup(tmp / 'b', {})
    row = next(e for e in ra.standalone_emulators_status() if e['key'] == 'dolphin')
    check('unpinned', (row['active'], row['platforms']), (False, []))
    check('offered for the Wii', [o['value'] for o in ra.standalone_options_for_platform('Wii', 'wii')], [PIN])
    check('not for the Wii U', ra.standalone_options_for_platform('Wii U', 'wiiu'), [])
    ra, _ = setup(tmp / 'c', {}, exe=None)
    row = next(e for e in ra.standalone_emulators_status() if e['key'] == 'dolphin')
    check('no RetroArch: it plays both', row['platforms'], ['gamecube', 'ngc', 'wii'])
    ra.save_dirs = {}
    ra.expected_save_dir = lambda: ''
    check('and has a save folder', ra._standalone_saves_dir() is not None, True)


def test_gamecube(tmp):
    ra, home = setup(tmp, {'ngc': PIN})
    rom = touch(tmp / 'roms/gc/mario.iso')
    own = home / '.var/app' / dol.FLATPAK_ID / 'data/dolphin-emu/GC/EUR/Card A'
    touch(own / '01-GP7P-SAVE.gci', gci('GP7P'))
    touch(own / '01-GALP-OTHER.gci', gci('GALP'))
    cmd, err = ra.build_launch_command(rom, 'GameCube', platform_slug='ngc')
    check('no error', err, None)
    card = tmp / 'saves/gc/User/GC/EUR/Card A'
    check('started', (cmd[:2], cmd[-2:]), (['flatpak', 'run'], ['-e', str(rom)]))
    o = options(cmd)
    check('the synced card', o['Dolphin.Core.GCIFolderAPathOverride'], str(card))
    check('a folder of saves', o['Dolphin.Core.SlotA'], '8')
    check('no question on closing', o['Dolphin.Interface.ConfirmStop'], 'False')
    check('may write there', f'--filesystem={card}' in cmd, True)
    check('and read the game', f'--filesystem={rom.parent}:ro' in cmd, True)
    check("the game's own save came along", [f.name for f in card.iterdir()], ['01-GP7P-SAVE.gci'])
    check("Dolphin's stays", len(list(own.iterdir())), 2)
    check('the menu knows its saves', ra._standalone_save_roots('dolphin'), [card])
    # Played on: never replaced. Deleted: never brought back.
    (card / '01-GP7P-SAVE.gci').write_bytes(gci('GP7P', body=b'newer'))
    ra.build_launch_command(rom, 'GameCube', platform_slug='ngc')
    check('a save here is kept', (card / '01-GP7P-SAVE.gci').read_bytes()[-5:], b'newer')
    (card / '01-GP7P-SAVE.gci').unlink()
    ra.build_launch_command(rom, 'GameCube', platform_slug='ngc')
    check('a deleted one stays deleted', list(card.iterdir()), [])


def test_sorting(tmp):
    for mode, folder in (('core', 'dolphin-emu/User'), ('content', 'gc/User'), ('flat', 'User')):
        ra, _ = setup(tmp / mode, {'ngc': PIN}, mode)
        rom = touch(tmp / mode / 'roms/gc/kirby.rvz')
        cmd, _ = ra.build_launch_command(rom, 'GameCube', platform_slug='ngc')
        check(f'where the core keeps it ({mode})', options(cmd)['Dolphin.Core.GCIFolderAPathOverride'],
              str(tmp / mode / 'saves' / folder / 'GC/USA/Card A'))


def test_wii(tmp):
    ra, home = setup(tmp, {'wii': PIN}, dolphin='/apps/dolphin-emu')
    rom = touch(tmp / 'roms/wii/spider.wbfs')
    data = home / 'mine/title/00010000/53413850/data'
    touch(data / 'game.sav', b'progress')
    touch(home / '.config/dolphin-emu/Dolphin.ini', f'[General]\nNANDRootPath = {home}/mine\n'.encode())
    cmd, err = ra.build_launch_command(rom, 'Wii', platform_slug='wii')
    nand = tmp / 'saves/wii/User/Wii'
    check('a program of its own', (cmd[0], err), ('/apps/dolphin-emu', None))
    check('the synced storage', options(cmd)['Dolphin.General.NANDRootPath'], str(nand))
    check("no card for a Wii game", 'Dolphin.Core.SlotA' in options(cmd), False)
    check("its save, from where its settings say",
          (nand / 'title/00010000/53413850/data/game.sav').read_bytes(), b'progress')


def test_retrodeck(tmp):
    home = r3.home_in(tmp)
    check('no RetroDECK', dol.bundled(home), None)
    comp = home / '.local/share/flatpak/app' / dol.APP_ID \
        / 'current/active/files/retrodeck/components/dolphin'
    touch(comp / 'bin/dolphin-emu')
    touch(comp / 'component_launcher.sh')
    check('never opened', dol.bundled(home), None)
    app = home / '.var/app' / dol.APP_ID
    touch(app / 'config/dolphin-emu/Dolphin.ini', b'NANDRootPath = /var/data/dolphin-emu/Wii/\n')
    check('RetroDECK has one', dol.bundled(home), (dol.EXECUTABLE, 'Dolphin (RetroDECK)'))
    check("its sandbox's path", dol._own_wii(dol.EXECUTABLE, home), app / 'data/dolphin-emu/Wii')
    cmd = dol.command(dol.EXECUTABLE, '/r/a.iso', {})
    check("through its own launcher", '--command=/app/retrodeck/components/dolphin/component_launcher.sh' in cmd, True)
    check('then the app', cmd[cmd.index(dol.APP_ID) + 1], '-b')


def test_falls_back(tmp):
    """Without knowing the game or the folder it would save where nothing syncs."""
    ra, _ = setup(tmp, {'ngc': PIN})
    unknown = touch(tmp / 'roms/gc/unknown.iso')
    check('unknown disc', ra.build_dolphin_launch_command(unknown, '/d', 'GameCube', 'ngc'), None)
    rom = touch(tmp / 'roms/a=b/mario.iso')
    check('a folder it would cut', ra.build_dolphin_launch_command(rom, '/d', 'GameCube', 'ngc'), None)
    ra.retroarch_executable = None
    ra._pinned_standalone_status = lambda *a: {'key': 'dolphin', 'name': 'Dolphin', 'installed': True,
                                               'executable': '/d', 'optional': True}
    check('and no core to turn to', ra.build_launch_command(unknown, 'GameCube', platform_slug='ngc'),
          (None, "Could not set up Dolphin's save folder for this game"))


def test_discs(tmp):
    ra, _ = setup(tmp, {'ngc': PIN})
    folder = tmp / 'roms/gc/Game'
    one, two = touch(folder / 'disc1.iso', b'11'), touch(folder / 'disc2.iso', b'2')
    m3u = touch(folder / 'Game.m3u', b'disc1.iso\ndisc2.iso\n')
    cmd, _ = ra.build_launch_command(m3u, 'GameCube', platform_slug='ngc')
    check('the playlist itself', cmd[-1], str(m3u))
    check('its card', 'Card A' in options(cmd)['Dolphin.Core.GCIFolderAPathOverride'], True)
    check('a folder gives its playlist', dol.disc_to_boot(folder), m3u)
    m3u.unlink()
    check('or its biggest file', dol.disc_to_boot(folder), one)
    check('both there', two.is_file(), True)


def test_restores_wait():
    real = emulator_saves._pids_named
    m = sync_core.AutoSyncManager.__new__(sync_core.AutoSyncManager)
    m.is_retroarch_running = lambda: False
    said = []
    m.log = said.append
    m._game_for_rom = lambda rom_id: {'platform_slug': 'wii'}
    try:
        emulator_saves._pids_named = lambda name: [1] if name == 'dolphin-emu' else []
        check('in use', m._dolphin_saves_in_use(), 'Dolphin')
        check('a card waits', m._restore_gci_save({'rom_id': 1}, None, None), False)
        check('a Wii save waits', m._restore_folder_save({'rom_id': 1}, None, None), False)
        check('and it is said', [('Dolphin is running' in s) for s in said], [True, True])
        emulator_saves._pids_named = lambda name: []
        check('free', m._dolphin_saves_in_use(), '')
    finally:
        emulator_saves._pids_named = real


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_') and callable(fn):
            if fn.__code__.co_argcount:
                with tempfile.TemporaryDirectory() as d:
                    fn(Path(d).resolve())
            else:
                fn()
    if FAILURES:
        sys.exit(f'{len(FAILURES)} failed')
    print('ok')
