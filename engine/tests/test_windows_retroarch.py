"""Windows RetroArch detection and launch against disposable directory trees."""

import io
import os
import zipfile
import zlib
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import sync_core, windows_retroarch  # noqa: E402


class Settings:
    def __init__(self):
        self.data = {}

    def get(self, section, key, default=''):
        return self.data.get((section, key), default)


def check(root):
    app = root / 'Oyun Alanı' / 'snapshot'
    app.mkdir(parents=True)
    exe = app / 'retroarch.exe'
    exe.touch()
    cfg = app / 'retroarch.cfg'
    cfg.write_text(
        'libretro_directory = ":\\Çekirdekler"\n'
        'savefile_directory = ":/Kayıtlar"\n'
        'savestate_directory = "Önceki durum"\n'
        'system_directory = ":/BIOS"\n', encoding='utf-8')
    cores = app / 'Çekirdekler'
    cores.mkdir()
    core = cores / 'mgba_libretro.dll'
    core.touch()
    (cores / 'msvcrt.dll').touch()
    (cores / 'gambatte_libretro.so').touch()

    settings = Settings()
    settings.data['RetroArch', 'custom_path'] = str(exe)
    ra = sync_core.RetroArchInterface.__new__(sync_core.RetroArchInterface)
    ra.settings = settings
    ra.bios_manager = None
    ra._init_bios_manager = lambda: None
    ra._profile_save_dirs = lambda: None
    ra._menu_toggle_combo = lambda: ''
    ra._info_dir_override = lambda *args: ''
    ra._gamescope_running = lambda: False
    ra.standalone_emulator_status = lambda *args: {}
    ra._resolve_installation()
    assert ra.retroarch_executable == str(exe)
    assert ra.cores_dir == cores
    assert ra.get_available_cores() == {'mgba': str(core)}
    assert ra.find_writable_cores_directory() == cores
    assert ra.expected_bios_dir() == str(app / 'BIOS')
    assert ra.save_dirs == {'saves': app / 'Kayıtlar', 'states': app / 'Önceki durum'}

    game = root / 'Pokémon Güneş.gba'
    game.touch()
    cmd, error = ra.build_launch_command(game, 'Game Boy Advance', 'mgba')
    assert not error, error
    assert cmd[:4] == [str(exe), '-L', str(core), str(game)]
    assert cmd[cmd.index('--config') + 1] == str(cfg)
    overlay = Path(cmd[cmd.index('--appendconfig') + 1]).read_text(encoding='utf-8')
    assert f'savestate_directory = "{app / "Önceki durum"}"' in overlay

    # Changing these in Settings must rebind both watcher and launch, even
    # before either destination exists. The original cfg remains user-owned.
    other = root / 'Yedek'
    other.mkdir()
    (other / 'mgba_libretro.dll').touch()
    custom = root / 'Özel durum'
    settings.data['Download', 'state_directory'] = str(custom)
    settings.data['RetroArch', 'cores_directory'] = str(other)
    ra._resolve_installation()
    assert ra.save_dirs['states'] == custom
    assert ra.save_dirs['saves'] == app / 'Kayıtlar'
    assert ra.find_writable_cores_directory() == other
    cmd, error = ra.build_launch_command(game, 'Game Boy Advance', 'mgba')
    assert not error, error
    assert cmd[2] == str(other / 'mgba_libretro.dll')
    overlay = Path(cmd[cmd.index('--appendconfig') + 1]).read_text(encoding='utf-8')
    assert f'savestate_directory = "{custom}"' in overlay and custom.is_dir()
    assert 'savestate_directory = "Önceki durum"' in cfg.read_text(encoding='utf-8')

    with patch.object(ra, '_launch_overlay_config', return_value=''):
        cmd, error = ra.build_launch_command(game, 'Game Boy Advance', 'mgba')
        assert not cmd and error

    # A local ZIP exercises the same installer as a real buildbot response.
    buf = io.BytesIO()
    payload = b'fixture'
    with zipfile.ZipFile(buf, 'w') as archive:
        archive.writestr('gpsp_libretro.dll', payload)
    ra.list_downloadable_cores = lambda: {
        'gpsp': {'file': 'gpsp_libretro.dll.zip', 'crc': f'{zlib.crc32(payload):08x}'}}
    ra._fetch_core_info = lambda core: None
    with patch('platform.machine', return_value='AMD64'), \
            patch.object(sync_core.requests, 'get') as get:
        response = get.return_value.__enter__.return_value
        response.headers = {}
        response.iter_content.return_value = [buf.getvalue()]
        assert ra.download_core('gpsp')['success']
        assert get.call_args.args[0].endswith('/windows/x86_64/latest/gpsp_libretro.dll.zip')
    assert (other / 'gpsp_libretro.dll').read_bytes() == payload
    settings.data['CoreOverrides', 'gba'] = 'gpsp'
    cmd, error = ra.build_launch_command(game, 'Game Boy Advance', platform_slug='gba')
    assert not error and cmd[2] == str(other / 'gpsp_libretro.dll')

    # The same config can put either tree inside the other, share a single
    # folder, or point at entirely separate locations. Discover each file once.
    del settings.data['Download', 'state_directory']
    for layout, (save, state) in enumerate((('S', 'S/T'), ('T/S', 'T'), ('A', 'A'), ('S', 'T'))):
        base = root / str(layout)
        saves, states = base / save, base / state
        for folder in (saves, states):
            folder.mkdir(parents=True, exist_ok=True)
        cfg.write_text(f'savefile_directory = "{saves}"\nsavestate_directory = "{states}"\n',
                       encoding='utf-8')
        (saves / 'Test.srm').touch()
        (states / 'Test.state3').touch()
        ra._resolve_installation()
        assert ra.save_dirs == {'saves': saves, 'states': states}
        files = ra.get_save_files()
        assert [Path(f['path']) for f in files['saves']] == [saves / 'Test.srm']
        assert [Path(f['path']) for f in files['states']] == [states / 'Test.state3']

    cfg.unlink()
    roaming = windows_retroarch.roaming_dir()
    roaming.mkdir(parents=True, exist_ok=True)
    (roaming / 'retroarch.cfg').touch()
    assert ra.find_retroarch_config_dir() == roaming
    settings.data['RetroArch', 'config_directory'] = str(other)
    assert ra.find_retroarch_config_dir() == other
    own = {'saves': root / 'P2/saves', 'states': root / 'P2/states'}
    ra._profile_save_dirs = lambda: own
    assert ra.find_retroarch_dirs() == own


if __name__ == '__main__':
    # Like desktop/backend/server.py, set only the log streams to UTF-8.
    # The isolated Windows runtime ignores PYTHONIOENCODING on redirected pipes.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    with tempfile.TemporaryDirectory() as directory, \
            patch.dict(os.environ, dict.fromkeys(('APPDATA', 'LOCALAPPDATA', 'HOME', 'USERPROFILE'), directory)), \
            patch.object(sync_core, 'IS_WINDOWS', True):
        check(Path(directory))
    print('ok   Windows portable and installed RetroArch paths, DLLs and launch')
