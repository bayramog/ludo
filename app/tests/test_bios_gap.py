"""#62: a core's firmware is matched on its path, never on its description."""
from pathlib import Path
from unittest import mock

import pytest

from ludo_app.backend import LudoBackend
from ludo_app.host import HostProfile

DESKTOP = HostProfile("1.0.0", "-x86_64.AppImage", Path("/tmp/desk-rt"), "desktop")
PATH = 'dolphin-emu/Sys/codehandler.bin'
DESC = f"Dolphin 'Sys' folder with {PATH}"
GAME = {'platform_slug': 'ngc'}


@pytest.fixture
def b(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    b = LudoBackend(host=DESKTOP)
    b._retroarch = mock.MagicMock()
    b._retroarch.describe_core_resolution.return_value = {'resolved_core': 'dolphin'}
    b._bios_dir = lambda: tmp_path / 'bios'
    b._server_firmware = lambda: {}
    b._required_firmware_for_core = lambda core: [(PATH, DESC)]
    return b


def test_present_file_is_not_missing(b):
    b._installed_bios_index = lambda: ({PATH.lower()}, {'codehandler.bin'})
    assert b._bios_gap(GAME, 'Nintendo GameCube') == {}


def test_missing_file_is_named_by_description(b):
    b._installed_bios_index = lambda: (set(), set())
    assert b._bios_gap(GAME, 'Nintendo GameCube')['missing_bios'] == [DESC]


@pytest.mark.parametrize('from_romm', [[], ['IPL.bin']])
async def test_a_core_gets_its_own_files_before_a_launch(b, from_romm):
    """Not from RomM, so without a connection to it too, and after its files."""
    order = []
    b._download_missing_bios_blocking = lambda gap: order.append('romm') or from_romm
    here = set()
    b._installed_bios_index = lambda: (here, set())
    b._romm_client = None

    def add(core):
        assert core == 'dolphin'
        order.append('libretro')
        here.add(PATH.lower())
        return ['Dolphin.zip'], []
    b._retroarch.add_core_system_files = add
    b._retroarch.get_available_cores.return_value = {'dolphin': '/c'}
    gap = b._bios_gap(GAME, 'Nintendo GameCube')
    assert await b._close_bios_gap(GAME, 'Nintendo GameCube', gap) == ({}, from_romm)
    assert order == ['romm', 'libretro']


async def test_a_standalone_emulator_asks_for_no_core_files(b):
    b._download_missing_bios_blocking = lambda gap: []
    b._retroarch.get_available_cores.return_value = {'dolphin': '/c'}
    gap = {'core': 'PCSX2', 'missing_bios': ['ps2.bin'], 'platform_slug': 'ps2'}
    assert await b._close_bios_gap(GAME, 'PlayStation 2', gap) == (gap, [])
    b._retroarch.add_core_system_files.assert_not_called()


def test_the_index_names_files_and_folders_but_no_core_data(b, tmp_path):
    for name in ('pcsx2/bios/PS2.bin', 'rpcs3/dev_hdd0/game/EBOOT.BIN'):
        path = tmp_path / 'bios' / name
        path.parent.mkdir(parents=True)
        path.write_bytes(b'x')
    rel, base = b._installed_bios_index()
    assert rel == {'pcsx2', 'pcsx2/bios', 'pcsx2/bios/ps2.bin', 'rpcs3', 'rpcs3/dev_hdd0'}
    assert base == {'pcsx2', 'bios', 'ps2.bin', 'rpcs3', 'dev_hdd0'}
