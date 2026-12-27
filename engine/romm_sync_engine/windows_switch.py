"""Windows Switch process guards for launches, profile changes and restores."""

import os
from pathlib import Path, PureWindowsPath

from . import switch_emulators


def eden_root(executable):
    """Eden decides this before reading qt-config.ini. Unlike Ryujinx it
    cannot relocate the whole profile with a command line flag."""
    if executable:
        portable = Path(executable).parent / 'user'
        if portable.is_dir():
            return portable
    roaming = Path(os.environ.get('APPDATA') or Path.home() / 'AppData' / 'Roaming')
    return roaming / 'eden'


def eden_root_matches(executable, path):
    if not path:
        return True
    try:
        return Path(path).resolve(strict=True) == eden_root(executable).resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        return False


def ryujinx_root_matches(executable, path):
    """Ryujinx ignores -r when it names the default directory. A portable
    build would silently open a different user's data in that case."""
    if not path:
        return True
    try:
        custom = Path(path)
        if not custom.is_absolute() or not custom.is_dir():
            return False
        roaming = Path(os.environ.get('APPDATA') or Path.home() / 'AppData' / 'Roaming')
        if executable and custom == roaming / 'Ryujinx':
            portable = Path(executable).parent / 'portable'
            return not portable.is_dir() or portable.resolve() == custom.resolve()
        return True
    except (OSError, RuntimeError, ValueError):
        return False


def launch_args(key, executable, settings):
    """Never let a missing pinned folder/account select a different player."""
    from . import eden_config, profiles, ryujinx

    custom = switch_emulators.setting(f'{key}_data_dir', settings)
    if key == 'eden':
        if not eden_root_matches(executable, custom):
            raise ValueError('Reset the data folder to use this Eden installation.')
        data = eden_root(executable)
        # Reject broken redirections before creating an account.
        eden_config.nand_dir(data)
        eden_config.save_root(data)
        if not profiles.profiles_in_use():
            return []
        index = profiles.eden_launch_index(data)
        if index is None:
            raise ValueError('Select a valid Eden user for this profile before playing.')
        return ['-u', str(index)]

    if not ryujinx_root_matches(executable, custom):
        raise ValueError('Select an available data folder for this Ryujinx build.')
    args = ['-r', str(custom)] if custom else []
    if not profiles.profiles_in_use():
        return args
    base = ryujinx.data_dir(settings)
    if not base or not ryujinx.users(base):
        # A clean install has no Switch account yet. Its first launch creates
        # the account list and the metadata needed for a later restore.
        from . import paths
        if paths.profile_id() == profiles.DEFAULT:
            return args
        raise ValueError('Set up Ryujinx once before playing with another profile.')
    user = profiles.ryujinx_user(create=True)
    if not user or 'user_id' not in user:
        raise ValueError('Select a valid Ryujinx user for this profile before playing.')
    choice = ryujinx.launch_user_args(base, user['user_id'])
    if not choice:
        raise ValueError('Give this Ryujinx user a unique name before playing.')
    return args + choice


def pids(key):
    """Recognise normal builds, forks and an explicitly selected, renamed exe."""
    import psutil
    from .sync_core import STANDALONE_EMULATORS

    names = {f'{stem}.exe'.casefold() for stem in STANDALONE_EMULATORS[key]['binaries']}
    selected = switch_emulators.setting(f'{key}_path')
    pinned = PureWindowsPath(selected) if selected else None
    result = []
    for proc in psutil.process_iter(['pid', 'name', 'exe']):
        info = proc.info
        name = (info['name'] or '').casefold()
        path = info['exe']
        if name in names or (pinned and path and PureWindowsPath(path) == pinned):
            result.append(info['pid'])
    return result


def request_close(pids):
    """Ask the emulator's UI to close. SIGTERM on Windows would kill it
    without giving it a chance to finish writing saves or ask the player."""
    import ctypes
    from ctypes import wintypes as w

    if not pids:
        return
    user = ctypes.WinDLL('user32', use_last_error=True)
    callback = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    user.EnumWindows.argtypes = [callback, w.LPARAM]
    user.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
    user.IsWindowVisible.argtypes = [w.HWND]
    user.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]

    @callback
    def close_window(hwnd, _):
        pid = w.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and user.IsWindowVisible(hwnd):
            user.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
        return True

    user.EnumWindows(close_window, 0)
