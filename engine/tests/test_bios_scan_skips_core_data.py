"""The BIOS scan leaves out what cores keep in the system folder besides firmware."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine.bios_manager import BiosManager  # noqa: E402

KEPT = ['scph5501.bin', 'dc/dc_boot.bin', 'pcsx2/bios/ps2.bin', 'rpcs3/PS3UPDAT.PUP',
        'rpcs3/data/redump/game.dkey', 'vita3k/firmware.pup', 'shadPS4/keys.json',
        'shadPS4/sys_modules/libSceNgs2.sprx', 'dolphin-emu/Sys/codehandler.bin',
        # Only a core's own folder: the same name elsewhere can hold firmware.
        'home/a.bin', 'dc/cache/b.bin']
SKIPPED = ['rpcs3/dev_hdd0/game/BLES00001/USRDIR/EBOOT.BIN', 'rpcs3/dev_flash/vsh/x.self',
           'vita3k/ux0/app/PCSE00001/eboot.bin', 'shadPS4/home/1000/savedata/save.dat',
           'shadPS4/temp/t.bin']


class Scan(unittest.TestCase):
    def test_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in KEPT + SKIPPED:
                path = Path(tmp) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'x')
            bios = BiosManager.__new__(BiosManager)
            bios.system_dir, bios.log = Path(tmp), self.fail
            bios.scan_installed_bios()
        found = {e['path'][len(tmp) + 1:] for e in bios.installed_bios.values()}
        self.assertEqual(found, set(KEPT))
        self.assertEqual(set(bios.installed_bios),
                         set(KEPT) | {Path(k).name for k in KEPT})


if __name__ == '__main__':
    unittest.main()
