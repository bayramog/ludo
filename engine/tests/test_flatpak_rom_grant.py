"""A Flatpak emulator is granted the ROM's folder for the run.

Run with `python3 engine/tests/test_flatpak_rom_grant.py`.

rommapp/ludo#34: Eden's Flatpak couldn't read ROMs under ~/Ludo and reported
"ROM format not supported". Updates and DLC are in a folder of their own.
"""

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine.sync_core import (  # noqa: E402
    STANDALONE_EMULATORS, RetroArchInterface, SettingsManager)


def main():
    failed = 0

    def check(label, got, want):
        nonlocal failed
        failed += got != want
        print('ok  ' if got == want else 'FAIL', label, '' if got == want else (got, want))

    with tempfile.TemporaryDirectory() as home:
        os.environ['HOME'] = home
        switch = Path(home) / 'roms/switch'
        game = switch / 'Pokémon Legends Arceus'
        game.mkdir(parents=True)
        rom = str(game / 'game.nsp')
        ra = RetroArchInterface.__new__(RetroArchInterface)
        ra.settings = SettingsManager()
        ra.settings.set('Download', 'rom_directory', str(switch.parent))
        spec = STANDALONE_EMULATORS['eden']

        def launch(executable='flatpak:dev.eden_emu.eden'):
            return ra.build_standalone_launch_command(rom, 'eden', spec, executable)

        run = ['flatpak', 'run', f'--filesystem={game}:ro']
        start = ['dev.eden_emu.eden', '-f', '-g', rom]
        check("the game's folder", launch(), run + start)
        add_ons = switch / 'extcontent'
        add_ons.mkdir()
        check('and its updates and DLC, beside it', launch(),
              run + [f'--filesystem={add_ons}:ro'] + start)
        check('an AppImage needs neither', launch('/x/Eden.AppImage'),
              ['/x/Eden.AppImage', '-f', '-g', rom])
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
