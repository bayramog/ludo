"""Read-only discovery for Windows desktop emulators.

The build picker, launch path and save readers must agree on an installation.
Never start a binary to identify it, search the working directory or walk
arbitrary ROM trees. A portable install elsewhere can always be pinned.
"""
import os
from functools import lru_cache
from pathlib import Path

from . import switch_emulators

# Also recognise readers that don't yet have a native launch spec. Finding
# one must not turn a save-only integration into a playable platform.
READERS = {
    'xemu': ('xemu', ('xemu',)),
    'vita3k': ('Vita3K', ('Vita3K',)),
    'ppsspp': ('PPSSPP', ('PPSSPPWindows64', 'PPSSPPWindows', 'PPSSPP')),
}


def specs():
    from .sync_core import STANDALONE_EMULATORS, OPTIONAL_STANDALONE_EMULATORS
    return {**STANDALONE_EMULATORS, **OPTIONAL_STANDALONE_EMULATORS,
            **{key: {'name': name, 'binaries': binaries}
               for key, (name, binaries) in READERS.items()}}


def validate_executable(value):
    path = Path(value).expanduser()
    if not path.is_absolute() or path.suffix.lower() != '.exe' or not path.is_file():
        raise ValueError('Choose an existing Windows executable (.exe).')
    return path


def validate_directory(value):
    path = Path(value).expanduser()
    if not path.is_absolute() or (path.exists() and not path.is_dir()):
        raise ValueError('Choose an absolute directory path.')
    return path


def _folder(name, fallback):
    path = Path(os.environ.get(name) or '')
    return path if path.is_absolute() else fallback


def _documents():
    # The Documents known folder can be redirected (e.g. OneDrive).
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as k:
            path = Path(os.path.expandvars(winreg.QueryValueEx(k, 'Personal')[0]))
            if path.is_absolute():
                return path
    except (ImportError, OSError, TypeError, ValueError):
        pass
    return Path.home() / 'Documents'


@lru_cache(maxsize=32)
def _children(base, modified_ns):
    # All emulator lookups share these roots. A changed directory timestamp
    # invalidates just that root, without a lasting cache of executable paths.
    return tuple(sorted(base.iterdir(), key=lambda p: p.name.casefold()))


def _locations(key, spec):
    home = Path.home()
    local = _folder('LOCALAPPDATA', home / 'AppData' / 'Local')
    names = {key.casefold(), spec['name'].casefold()}
    names.update(n.casefold() for n in spec['binaries'])
    # One level only, so side-by-side builds like "Eden Nightly" and
    # "PCSX2-v2.9" appear separately, in a deterministic order.
    for base in (_folder('ProgramFiles', None), _folder('ProgramFiles(x86)', None),
                 local / 'Programs', local, _folder('APPDATA', home / 'AppData' / 'Roaming'),
                 home / 'Emulators', home / 'Games', _documents() / 'Emulators'):
        if base is None:
            continue
        try:
            for folder in _children(base, base.stat().st_mtime_ns):
                name = folder.name.casefold()
                if name in names or any(name.startswith((n + ' ', n + '-', n + '_'))
                                        for n in names):
                    yield folder
        except OSError:
            continue
    for entry in os.environ.get('PATH', '').split(os.pathsep):
        path = Path(entry.strip('"'))
        if path.is_absolute():
            yield path


def candidates(key, spec):
    seen = set()
    for folder in _locations(key, spec):
        for stem in spec['binaries']:
            path = folder / (stem + '.exe')
            if path in seen:
                continue
            seen.add(path)
            if path.is_file():
                yield str(path)


def builds(key, spec):
    from .sync_core import standalone_usable
    found = list(candidates(key, spec))
    auto = next((exe for exe in found if standalone_usable(spec, exe)),
                found[0] if found else '')
    return [{'path': exe, 'label': f"{spec['name']} ({Path(exe).parent.name})",
             'kind': 'path', 'current': exe == auto} for exe in found]


def executable(key, spec, settings=None):
    from .sync_core import standalone_usable
    custom = switch_emulators.setting(f'{key}_path', settings)
    if custom:
        try:
            return str(validate_executable(custom))
        except (OSError, ValueError):
            pass  # A removed build falls back to the usual search.
    first = ''
    for exe in candidates(key, spec):
        if standalone_usable(spec, exe):
            return exe
        first = first or exe
    return first


def data_dir(key, exe, settings=None):
    """Where Ludo should look. Never create a save directory during discovery."""
    custom = switch_emulators.setting(f'{key}_data_dir', settings)
    if custom:
        return Path(custom).expanduser()
    home = Path.home()
    roaming = _folder('APPDATA', home / 'AppData' / 'Roaming')
    if exe:
        beside = Path(exe).parent
        if key in ('pcsx2', 'armsx2', 'xenia') and (beside / 'portable.txt').is_file():
            return beside
        if key in ('ryujinx', 'cemu', 'rpcs3') and (beside / 'portable').is_dir():
            return beside / 'portable'
        if key == 'eden' and (beside / 'user').is_dir():
            return beside / 'user'
        if key == 'rpcs3' or (key == 'cemu' and (beside / 'settings.xml').is_file()):
            return beside
        if key == 'ppsspp' and (beside / 'memstick').is_dir():
            return beside / 'memstick'
    if key in ('pcsx2', 'armsx2', 'xenia', 'ppsspp'):
        return _documents() / {'pcsx2': 'PCSX2', 'armsx2': 'ARMSX2',
                               'xenia': 'Xenia', 'ppsspp': 'PPSSPP'}[key]
    return roaming / {'ryujinx': 'Ryujinx', 'cemu': 'Cemu', 'vita3k': 'Vita3K',
                      'xemu': 'xemu/xemu'}.get(key, key)


def status(settings):
    rows = []
    for key, spec in specs().items():
        exe = executable(key, spec, settings)
        rows.append({'key': key, 'name': spec['name'], 'executable': exe,
                     'data_directory': str(data_dir(key, exe, settings)),
                     'custom_path': switch_emulators.setting(f'{key}_path', settings),
                     'custom_data_directory': switch_emulators.setting(f'{key}_data_dir', settings)})
    return rows
