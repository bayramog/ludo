"""Per-application filesystem locations.

The engine is shared by more than one frontend, and each one owns its own
state directory: on Linux the GTK app keeps ``~/.config/romm-retroarch-sync``
while Ludo uses ``~/.config/ludo``. New Windows installs use LOCALAPPDATA.
Nothing is shared between applications.

Frontends call :func:`set_app_id` once, before touching anything else in the
engine. The default keeps the GTK app working without any changes on its side.
"""

import os
import sys
from pathlib import Path

DEFAULT_APP_ID = "romm-retroarch-sync"
DEFAULT_CLIENT_NAME = "RomM-RetroArch-Sync"
# The GTK app's library folder, and the name every build used before Ludo
# existed. Kept as the default so the GTK side needs no change.
DEFAULT_LIBRARY_DIR_NAME = "RomMSync"

_app_id = DEFAULT_APP_ID
_client_name = DEFAULT_CLIENT_NAME
_library_dir_name = DEFAULT_LIBRARY_DIR_NAME
_locked = False
_installation = None


def set_installation(profile) -> None:
    """Bind an explicit installation before resolving per-account state.

    Installation changes require a backend restart, just like account changes.
    The legacy installation deliberately retains all existing locations.
    """
    global _installation
    if _profile_locked:
        raise RuntimeError('select the installation before resolving config paths')
    _installation = profile


def installation():
    return _installation


def installation_dir() -> Path:
    if _installation is not None:
        _installation.require_connected()
    if _installation is None or _installation.id == 'legacy':
        return machine_dir()
    return machine_dir() / 'installations' / _installation.id


def _validate_directory_name(name: str) -> None:
    """Names are one directory component on every supported platform."""
    if (not name or name in ('.', '..') or name.endswith((' ', '.'))
            or any(c in '<>:"/\\|?*' or ord(c) < 32 for c in name)
            or name.split('.')[0].upper() in {
                'CON', 'PRN', 'AUX', 'NUL',
                *(f'COM{i}' for i in '123456789¹²³'),
                *(f'LPT{i}' for i in '123456789¹²³'),
            }):
        raise ValueError(f"invalid directory name: {name!r}")


def set_app_id(app_id: str) -> None:
    """Select the application's per-user state directory.

    Must be called before the first :func:`config_dir` call. Calling it after
    the fact means some state has already been read from or written to the
    wrong directory, so that raises rather than silently splitting an app's
    files across two locations.
    """
    global _app_id
    _validate_directory_name(app_id)
    if _locked and app_id != _app_id:
        raise RuntimeError(
            f"set_app_id({app_id!r}) called after paths were already resolved "
            f"as {_app_id!r}; move the call earlier in startup"
        )
    _app_id = app_id


def app_id() -> str:
    return _app_id


def set_client_name(name: str) -> None:
    """Set how this app identifies itself to the RomM server.

    Sent as the ``client`` field when registering a device and as the
    User-Agent, so RomM shows each frontend as a distinct client.
    """
    global _client_name
    _client_name = name


def client_name() -> str:
    return _client_name


def set_library_dir_name(name: str) -> None:
    """Name of the home-directory folder holding downloads, covers and icons.

    Ludo calls this with "Ludo"; the GTK app leaves it alone and keeps
    ``~/RomMSync``.
    """
    global _library_dir_name
    _validate_directory_name(name)
    _library_dir_name = name


def library_dir() -> Path:
    """Default home for downloaded ROMs, covers and generated icons.

    An existing ``~/RomMSync`` wins over this app's own name: renaming the app
    must not strand a library that is already on disk. Only a user with no
    legacy folder gets ``~/<name>``, so the change is invisible to everyone
    who has been using either app.

    Not created here — callers that write make their own subdirectory, and a
    folder conjured up just by asking the question would defeat the check above.
    """
    if _installation is not None:
        _installation.require_connected()
    if _installation is not None and _installation.id != 'legacy':
        return installation_dir() / 'library'
    legacy = Path.home() / DEFAULT_LIBRARY_DIR_NAME
    if _library_dir_name != DEFAULT_LIBRARY_DIR_NAME and legacy.is_dir():
        return legacy
    return Path.home() / _library_dir_name


DEFAULT_PROFILE = "default"
_profile = DEFAULT_PROFILE
_profile_locked = False


def _validate_profile(profile_id: str) -> None:
    _validate_directory_name(profile_id)
    if profile_id.startswith('.'):
        raise ValueError(f"invalid profile id: {profile_id!r}")


def set_profile(profile_id: str) -> None:
    """Point per-person state at a profile (see profiles.py).

    The default profile is the app's own state directory, unchanged from
    before profiles existed, so an install that never adds a second profile
    reads and writes exactly the files it always did. Like set_app_id, this
    must happen before the first config_dir() call.
    """
    global _profile
    _validate_profile(profile_id)
    if _profile_locked and profile_id != _profile:
        raise RuntimeError(
            f"set_profile({profile_id!r}) called after paths were already resolved "
            f"as {_profile!r}; move the call earlier in startup"
        )
    _profile = profile_id


def profile_id() -> str:
    return _profile


def machine_dir() -> Path:
    """State shared by every profile on this machine: the profile list, and
    records of what is installed into emulators (firmware, keys, Switch
    content), which belong to the machine rather than to whoever installed
    them. Created on first use.

    Linux/Decky retain ~/.config. New Windows installs use non-roaming
    LOCALAPPDATA, independent of the executable's location. An existing legacy
    root stays authoritative for every profile; resolving a path never moves
    credentials or splits machine state between the old and new roots.
    """
    global _locked
    _locked = True
    d = Path.home() / ".config" / _app_id
    if sys.platform == 'win32' and not d.exists():
        local = os.environ.get('LOCALAPPDATA')
        root = Path(local) if local else Path.home() / 'AppData' / 'Local'
        if not root.is_absolute():
            raise ValueError('LOCALAPPDATA must be an absolute path')
        d = root / _app_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def profile_dir(profile: str) -> Path:
    """Where a profile's own state lives (not created here)."""
    _validate_profile(profile)
    if _installation is not None:
        _installation.require_connected()
    if _installation is not None and _installation.id != 'legacy':
        return _installation.state_dir(profile)
    if profile == DEFAULT_PROFILE:
        return machine_dir()
    return machine_dir() / "profiles" / profile


def config_dir() -> Path:
    """The current profile's state directory. Created on first use."""
    global _profile_locked
    if _installation is not None:
        _installation.require_connected()
    _profile_locked = True
    d = profile_dir(_profile)
    d.mkdir(parents=True, exist_ok=True)
    return d


def cache_dir() -> Path:
    """The current profile's cache: save staging, backups, sync records."""
    return config_dir() / "cache"


def machine_cache_dir() -> Path:
    """Cache shared by every profile: downloads of firmware and core data."""
    return installation_dir() / "cache"


def canonical_fs_path(path):
    """Return an existing path with Windows 8.3 short names expanded.

    Path.resolve() does not always expand ``RUNNER~1``-style names, so
    containment checks like Path.relative_to can fail when one side was
    created with the long name and the other came from TEMP or a shortcut.
    GetLongPathNameW is preferred; os.path.realpath is the fallback. A path
    that does not exist is expanded at the longest existing prefix and the
    remaining parts are appended. Non-Windows hosts just resolve().
    """
    path = Path(path)
    if os.name != 'nt':
        try:
            return path.resolve()
        except OSError:
            return path
    try:
        expanded = _windows_long_path(path)
    except OSError:
        try:
            expanded = Path(_strip_extended_path(os.path.realpath(path)))
        except OSError:
            return path
    return Path(_strip_extended_path(expanded))


def _strip_extended_path(path):
    value = str(path)
    prefix = '\\\\?\\'
    unc = prefix + 'unc' + prefix[-1]
    if value.casefold().startswith(unc.casefold()):
        return '\\\\' + value[8:]
    if value.startswith(prefix):
        return value[4:]
    return value


def _windows_long_path(path):
    import ctypes
    from ctypes import wintypes

    GetLongPathNameW = ctypes.windll.kernel32.GetLongPathNameW
    GetLongPathNameW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
    GetLongPathNameW.restype = wintypes.DWORD

    suffix = []
    current = Path(path)
    while True:
        text = str(current)
        size = GetLongPathNameW(text, None, 0)
        if size:
            buf = ctypes.create_unicode_buffer(size)
            written = GetLongPathNameW(text, buf, size)
            if written:
                long_name = Path(buf.value)
                return long_name.joinpath(*reversed(suffix)) if suffix else long_name
        if current.parent == current:
            break
        suffix.append(current.name)
        current = current.parent
    return Path(path)

