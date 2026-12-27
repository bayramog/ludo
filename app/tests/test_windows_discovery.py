"""Windows desktop integration at the app/engine boundary, with no real user data."""
import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from ludo_app import backend
from romm_sync_engine import paths, profiles, switch_emulators, sync_core, windows_emulators as windows


class Settings:
    def __init__(self):
        self.values = {}

    def get(self, section, key, fallback=''):
        return self.values.get((section, key), fallback)

    def set(self, section, key, value):
        self.values[section, key] = value


@pytest.fixture
def desktop(monkeypatch, tmp_path):
    for name in ('HOME', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA', 'ProgramFiles',
                 'ProgramFiles(x86)', 'PATH'):
        monkeypatch.setenv(name, str(tmp_path / name))
    monkeypatch.setattr(windows, '_documents', lambda: tmp_path / 'Belgeler')
    monkeypatch.setattr(backend, 'sys', SimpleNamespace(platform='win32'))
    monkeypatch.setattr(sync_core, 'IS_WINDOWS', True)
    monkeypatch.setattr(switch_emulators, 'IS_WINDOWS', True)
    monkeypatch.setattr(windows.windows_portable, 'local_drives', lambda: (Path(tmp_path.anchor),))
    monkeypatch.setattr(windows.windows_portable, 'COMMON_ROOTS', ())
    monkeypatch.setattr(backend.emulator_saves, 'eden_is_running', lambda: False)
    monkeypatch.setattr(backend.emulator_saves, 'ryujinx_is_running', lambda: False)
    b = backend.LudoBackend.__new__(backend.LudoBackend)
    b._settings = Settings()
    b._romm_client = None
    b._stop_sync = lambda: None
    b._start_sync = lambda: None
    b._retroarch = None
    return b


def test_same_name_new_devices_do_not_share_an_identifier(desktop):
    a, b = desktop._settings, Settings()
    a.set('Device', 'device_platform', 'Linux')
    assert backend._device_platform(a) == 'Windows'
    ident = desktop._pairing_identifier(a, 'Ludo')
    assert ident == desktop._pairing_identifier(a, 'Yeni ad')
    assert ident != desktop._pairing_identifier(b, 'Ludo')
    a.set('Device', 'device_id', 'linked')
    a.set('Device', 'client_identifier', 'existing')
    assert desktop._pairing_identifier(a, 'Ludo') == 'existing'


def test_windows_settings_preserve_existing_device(desktop, tmp_path, monkeypatch):
    monkeypatch.setattr(sync_core, 'config_dir', lambda: tmp_path)
    settings = sync_core.SettingsManager()
    assert settings.get('Device', 'device_platform') == 'Windows'
    settings.set('Device', 'device_id', 'keep')
    settings.set('Device', 'device_platform', 'Linux')
    settings.load_settings()
    assert settings.get('Device', 'device_platform') == 'Windows'
    assert settings.get('Device', 'device_id') == 'keep'


def test_windows_profile_roots_preserve_w2(desktop, tmp_path, monkeypatch):
    monkeypatch.setattr(paths, 'sys', SimpleNamespace(platform='win32'))
    monkeypatch.setattr(paths, '_app_id', 'ludo')
    monkeypatch.setattr(paths, '_locked', False)
    legacy = Path.home() / '.config' / 'ludo'
    legacy.mkdir(parents=True)
    assert paths.machine_dir() == legacy
    assert paths.profile_dir('p-a') == legacy / 'profiles' / 'p-a'
    with pytest.raises(ValueError):
        paths.profile_dir('x\\..\\other')
    legacy.rmdir()
    assert paths.machine_dir() == tmp_path / 'LOCALAPPDATA' / 'ludo'


def test_windows_build_picker_and_custom_paths(desktop, tmp_path):
    stable = tmp_path / 'ProgramFiles' / 'eden' / 'eden.exe'
    nightly = Path.home() / 'Emulators' / 'Eden Nightly' / 'eden.exe'
    data = nightly.parent / 'user'
    for exe in (stable, nightly):
        exe.parent.mkdir(parents=True)
        exe.touch()
    data.mkdir(parents=True)
    spec = sync_core.standalone_spec('eden')
    picker = asyncio.run(desktop.list_emulator_builds('eden'))
    assert [b['path'] for b in picker['builds']] == list(map(str, (stable, nightly)))
    assert [b['current'] for b in picker['builds']] == [True, False]
    assert not picker['shares_state']
    result = asyncio.run(desktop.set_windows_emulator_paths('eden', str(nightly), str(data)))
    assert result['success']
    assert sync_core.find_standalone_executable('eden', spec, desktop._settings) == str(nightly)
    assert windows.data_dir('eden', nightly, desktop._settings) == data
    before = desktop._settings.values.copy()
    for key, exe, root in [('eden', str(stable), str(data)),
                           ('eden', str(stable), str(data / 'missing')),
                           ('eden', str(data), ''), ('unknown', str(stable), '')]:
        assert not asyncio.run(desktop.set_windows_emulator_paths(key, exe, root))['success']
        assert desktop._settings.values == before
    assert asyncio.run(desktop.set_windows_emulator_paths('eden', '', ''))['success']
    assert sync_core.find_standalone_executable('eden', spec, desktop._settings) == str(stable)


def test_pcsx2_settings_preserve_the_previous_install_on_error(desktop, tmp_path, monkeypatch):
    import psutil

    change = desktop.set_windows_emulator_paths
    settings = desktop._settings
    exe = tmp_path / 'my emulator.exe'
    exe.write_bytes(b'MZ')
    data = tmp_path / 'PCSX2'
    data.mkdir()
    processes = []
    monkeypatch.setattr(psutil, 'process_iter', lambda fields: processes)
    assert asyncio.run(change('pcsx2', str(exe), ''))['status'] == 'gamecfg'
    exe.write_bytes(b'MZ -gamecfg -datapath')
    assert asyncio.run(change('pcsx2', str(exe), str(data)))['success']
    assert settings.get('Emulators', 'pcsx2_data_dir') == str(data)
    assert settings.get('Emulators', 'pcsx2_path') == str(exe)
    before = settings.values.copy()
    for path in (exe, tmp_path / 'RetroArch.exe', tmp_path / 'pcsx2-qt.exe'):
        processes[:] = [SimpleNamespace(info={'name': path.name, 'exe': str(path), 'pid': 123})]
        assert asyncio.run(change('pcsx2', '', ''))['status'] == 'running'
    processes.clear()
    (tmp_path / 'portable.ini').touch()
    assert not asyncio.run(change('pcsx2', str(exe), str(tmp_path.parent)))['success']
    assert before == settings.values
    assert asyncio.run(change('pcsx2', str(exe), str(tmp_path)))['success']
    assert not (tmp_path / 'inis').exists()
    assert asyncio.run(change('pcsx2', '', ''))['success']


def test_cemu_settings_and_mlc_are_independent(desktop, tmp_path, monkeypatch):
    exe = tmp_path / 'Taşınabilir' / 'Cemu.exe'
    root = exe.parent / 'portable'
    root.mkdir(parents=True)
    exe.touch()
    mlc = tmp_path / 'Ayrı sürücü' / 'Wii U'
    mlc.mkdir(parents=True)
    settings = desktop._settings
    settings.set('Emulators', 'cemu_data_dir', str(tmp_path / 'old'))
    change = desktop.set_windows_emulator_paths
    monkeypatch.setattr(windows, 'pids', lambda *args: [])
    assert asyncio.run(change('cemu', str(exe), str(mlc)))['success']
    assert settings.get('Emulators', 'cemu_mlc_dir') == str(mlc)
    assert not settings.get('Emulators', 'cemu_data_dir')
    assert windows.data_dir('cemu', exe, settings) == root
    assert not (root / 'settings.xml').exists()
    before = settings.values.copy()
    result = asyncio.run(change('cemu', str(exe), str(tmp_path / 'missing')))
    assert not result['success'] and result['status'] == 'cemu-mlc'
    desktop._retroarch = object()
    for running in ('cemu', 'retroarch'):
        monkeypatch.setattr(backend.emulator_saves, 'cemu_is_running', lambda: running == 'cemu')
        monkeypatch.setattr(windows, 'pids', lambda key, *_: [42] if key == running else [])
        assert asyncio.run(change('cemu', str(exe), ''))['status'] == 'running'
        assert asyncio.run(desktop.set_core_override('wiiu', 'cemu'))['status'] == 'running'
    result = asyncio.run(desktop.set_library_paths(str(tmp_path), str(mlc)))
    assert result['status'] == 'running'
    assert settings.values == before
    desktop._retroarch = None
    monkeypatch.setattr(windows, 'pids', lambda *args: [])
    assert asyncio.run(change('cemu', str(exe), ''))['success']
    assert not settings.get('Emulators', 'cemu_mlc_dir')


def test_standalone_without_retroarch(desktop, tmp_path):
    exe = tmp_path / 'Oyun Arşivi' / 'Ryujinx.exe'
    folder = exe.parent / 'portable'
    folder.mkdir(parents=True)
    exe.touch()
    desktop._settings.set('Emulators', 'ryujinx_path', str(exe))
    ra = sync_core.RetroArchInterface.__new__(sync_core.RetroArchInterface)
    ra.settings = desktop._settings
    ra.retroarch_executable = None
    status = ra.standalone_emulator_status('Nintendo Switch', 'switch')
    assert status['installed'] and status['executable'] == str(exe)
    assert windows.data_dir('ryujinx', exe, desktop._settings) == folder
    assert windows.data_dir('xenia', '', desktop._settings) == tmp_path / 'Belgeler' / 'Xenia'
    assert windows.data_dir('pcsx2', '', desktop._settings) == tmp_path / 'Belgeler' / 'PCSX2'
    assert windows.data_dir('eden', '', desktop._settings) == tmp_path / 'APPDATA' / 'eden'
    assert not (tmp_path / 'APPDATA').exists()


def test_library_paths_are_checked_as_a_group(desktop, tmp_path):
    exe = tmp_path / 'RetroArch.exe'
    exe.touch()
    folder = str(tmp_path / 'Çekirdek Arşivi')
    change = desktop.set_library_paths
    assert not asyncio.run(change(folder, None, None, 'relative.exe'))['success']
    assert desktop._settings.values == {}
    result = asyncio.run(change(None, None, None, str(exe), folder, folder, folder))
    assert result['success']
    assert desktop._settings.get('RetroArch', 'cores_directory') == folder
    assert desktop._settings.get('RetroArch', 'config_directory') == folder
    assert desktop._settings.get('Download', 'state_directory') == folder
    assert asyncio.run(change(state_directory=''))['success']
    assert desktop._settings.get('Download', 'state_directory') == ''



def test_scan_never_pins_or_runs_an_executable(desktop, tmp_path):
    exe = tmp_path / 'Diğer' / 'a' / 'b' / 'Ryujinx.exe'
    exe.parent.mkdir(parents=True)
    exe.touch()
    scan = desktop.scan_windows_emulators
    result = asyncio.run(scan('ryujinx', str(tmp_path)))
    assert result['success'] and not result['truncated']
    assert [row['path'] for row in result['builds']] == [str(exe)]
    assert not asyncio.run(scan('ryujinx', 'relative'))['success']
    assert not asyncio.run(scan('other', str(tmp_path)))['success']
    assert desktop._settings.values == {}


def test_cannot_change_switch_settings_during_play(desktop, tmp_path, monkeypatch):
    exe = tmp_path / 'Ryujinx.exe'
    exe.touch()
    desktop._settings.set('Emulators', 'ryujinx_path', str(exe))
    before = desktop._settings.values.copy()
    desktop._auto_sync = object()
    monkeypatch.setattr(backend.emulator_saves, 'eden_is_running', lambda: True)
    change = desktop.set_windows_emulator_paths('ryujinx', str(exe), str(tmp_path))
    assert asyncio.run(change)['status'] == 'running'
    assert asyncio.run(desktop.set_switch_emulator('ryujinx'))['status'] == 'running'
    assert desktop._settings.values == before


def test_ryujinx_first_save_hint_is_read_only(desktop, tmp_path, monkeypatch):
    desktop._auto_sync = object()
    monkeypatch.setattr(switch_emulators, 'active', lambda settings: 'ryujinx')
    monkeypatch.setattr(desktop, '_switch_identity', lambda *args: {'base_id': 'abcd'})
    monkeypatch.setattr(backend.ryujinx, 'data_dir', lambda settings: tmp_path)
    monkeypatch.setattr(profiles, 'ryujinx_user', lambda create: None if not create else pytest.fail())
    assert desktop._ryujinx_save_pending({})
    monkeypatch.setattr(backend.ryujinx, 'current_user', lambda base: 'user')
    assert desktop._ryujinx_save_pending({})
    assert not list(tmp_path.iterdir())
    monkeypatch.setattr(backend.ryujinx, 'save_parts', lambda *args: {'ABCD': {}})
    assert not desktop._ryujinx_save_pending({})
