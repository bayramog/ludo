"""Read-only discovery for Windows desktop emulators.

The build picker, launch path and save readers must agree on an installation.
Never start a binary to identify it, search the working directory or walk
arbitrary trees during automatic discovery. Deeper searches are opt-in.
"""
import os
import stat
from functools import lru_cache
from itertools import islice
from pathlib import Path

from . import switch_emulators, windows_portable

# Also recognise readers that don't yet have a native launch spec. Finding
# one must not turn a save-only integration into a playable platform.
READERS = {
    'ppsspp': ('PPSSPP', ('PPSSPPWindows64', 'PPSSPPWindows', 'PPSSPP')),
}


def specs():
    from .sync_core import STANDALONE_EMULATORS, OPTIONAL_STANDALONE_EMULATORS
    return {**STANDALONE_EMULATORS, **OPTIONAL_STANDALONE_EMULATORS,
            **{key: {'name': name, 'binaries': binaries}
               for key, (name, binaries) in READERS.items()}}


def checked(root, *parts):
    """Reject junctions, symlinks and shared files below a resolved drive."""
    path = root
    for part in parts:
        path = path / part
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        if (stat.S_ISLNK(info.st_mode)
                or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or (not stat.S_ISDIR(info.st_mode) and
                    (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1))):
            raise ValueError(f'Unsafe emulator path: {path}')
    return path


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


@lru_cache(maxsize=64)
def _children(base, modified_ns, portable):
    # All emulator lookups share these roots. A changed directory timestamp
    # invalidates just that root, without a lasting cache of executable paths.
    with os.scandir(base) as entries:
        # A drive root or Games folder can hold a whole ROM collection.
        folders = islice(entries, 1024) if portable else entries
        return tuple(sorted((Path(e.path) for e in folders), key=lambda p: p.name.casefold()))


def _locations(key, spec):
    home = Path.home()
    local = _folder('LOCALAPPDATA', home / 'AppData' / 'Local')
    names = {key.casefold(), spec['name'].casefold()}
    names.update(n.casefold() for n in spec['binaries'])
    drives = windows_portable.local_drives()

    def installs(base, portable=False):
        if base is None or not windows_portable.directory(base, drives):
            return
        if portable:
            yield base
        try:
            # One level only, including side-by-side builds like "Eden Nightly".
            for folder in _children(base, base.stat().st_mtime_ns, portable):
                name = folder.name.casefold()
                if name in names or any(name.startswith((n + ' ', n + '-', n + '_'))
                                        for n in names):
                    if windows_portable.directory(folder, drives):
                        yield folder
        except OSError:
            return

    for base in (_folder('ProgramFiles', None), _folder('ProgramFiles(x86)', None),
                 local / 'Programs', local, _folder('APPDATA', home / 'AppData' / 'Roaming'),
                 home / 'Emulators', home / 'Games', _documents() / 'Emulators'):
        yield from installs(base)
    for entry in os.environ.get('PATH', '').split(os.pathsep):
        path = Path(entry.strip('"'))
        if windows_portable.directory(path, drives):
            yield path
    # Keep existing install and PATH precedence when a USB drive is attached.
    for drive in drives:
        for relative in windows_portable.COMMON_ROOTS:
            yield from installs(drive / relative, portable=True)


def candidates(key, spec):
    seen = set()
    for folder in _locations(key, spec):
        for stem in spec['binaries']:
            path = folder / (stem + '.exe')
            if path in seen:
                continue
            seen.add(path)
            if windows_portable.regular_file(path):
                yield str(path)


def builds(key, spec):
    from .sync_core import standalone_usable
    found = list(candidates(key, spec))
    auto = next((exe for exe in found if standalone_usable(spec, exe)),
                found[0] if found else '')
    return _build_rows(spec, found, auto)


def _build_rows(spec, found, auto=None):
    # "Eden" can be the folder name on more than one volume.
    return [{'path': exe, 'label': f"{spec['name']} ({Path(exe).parent})",
             'kind': 'path', 'current': exe == auto} for exe in found]


# RetroArch has its own settings and launch path. Share the search without
# registering it as a standalone emulator or routing it through that picker.
RETROARCH = {'name': 'RetroArch', 'binaries': ('retroarch',)}


def scan_portable(key, root):
    spec = RETROARCH if key == 'retroarch' else specs().get(key)
    if not spec or not spec.get('binaries'):
        raise ValueError('Unknown Windows emulator.')
    paths, truncated, skipped = windows_portable.scan(root, spec['binaries'])
    return {'builds': _build_rows(spec, sorted(paths, key=str.casefold)),
            'truncated': truncated, 'skipped': skipped}


def executable(key, spec, settings=None, *, automatic=False):
    from .sync_core import standalone_usable
    custom = '' if automatic else switch_emulators.setting(f'{key}_path', settings)
    if custom:
        try:
            return str(validate_executable(custom))
        except (OSError, ValueError):
            # A detached portable console may have its own user and saves.
            # Keep the pin until the drive returns or the user chooses again.
            if key in ('cemu', 'pcsx2', 'armsx2', 'rpcs3', 'xenia', 'xemu', 'vita3k', 'shadps4') or key in switch_emulators.KEYS:
                return ''
    first = ''
    for exe in candidates(key, spec):
        if standalone_usable(spec, exe):
            return exe
        first = first or exe
    return first


def data_dir(key, exe, settings=None):
    """Where Ludo should look. Never create a save directory during discovery."""
    if exe and key in ('pcsx2', 'armsx2'):
        from . import windows_pcsx2
        return windows_pcsx2.data_root(exe, key, settings)[0]
    if exe and key == 'shadps4':
        from . import windows_shadps4
        return windows_shadps4.installation(exe, settings).root
    if exe and key == 'vita3k':
        from . import windows_vita3k
        return windows_vita3k.installation(exe, settings).root
    if exe and key == 'xemu':
        from . import windows_xemu
        return windows_xemu.config_dir(Path(exe), settings)
    if exe and key == 'xenia':
        from . import windows_xenia
        return windows_xenia.config_dir(Path(exe), settings)
    if exe and key == 'rpcs3':
        from . import windows_rpcs3
        return windows_rpcs3.root_dir(exe, settings)
    custom = switch_emulators.setting(f'{key}_data_dir', settings)
    if custom and key != 'cemu':
        return Path(custom).expanduser()
    home = Path.home()
    roaming = _folder('APPDATA', home / 'AppData' / 'Roaming')
    if exe:
        beside = Path(exe).parent
        from . import windows_retrobat
        if key == 'ryujinx':
            portable = windows_retrobat.storage(key, exe)
            if portable:
                return portable
        if key == 'eden' and windows_retrobat.installation(exe):
            return beside / 'user'

        if key in READERS and windows_retrobat.installation(exe):
            return beside

        if key in ('ryujinx', 'cemu') and (beside / 'portable').is_dir():
            return beside / 'portable'
        if key == 'eden' and (beside / 'user').is_dir():
            return beside / 'user'
        if key == 'cemu' and (beside / 'settings.xml').is_file():
            return beside
        if key == 'ppsspp' and (beside / 'memstick').is_dir():
            return beside / 'memstick'
    if key in ('pcsx2', 'armsx2', 'xenia', 'ppsspp'):
        return _documents() / {'pcsx2': 'PCSX2', 'armsx2': 'ARMSX2',
                               'xenia': 'Xenia', 'ppsspp': 'PPSSPP'}[key]
    return roaming / {'ryujinx': 'Ryujinx', 'cemu': 'Cemu', 'vita3k': 'Vita3K',
                      'xemu': 'xemu/xemu'}.get(key, key)


def _match_process(key, settings, *, monitor=False):
    """Recognise normal builds, forks and an explicitly selected, renamed exe."""
    from pathlib import PureWindowsPath

    if key == 'retroarch':
        source = settings if settings is not None else switch_emulators._shared_settings()
        selected = source.get('RetroArch', 'custom_path', '') if source else ''
        spec = RETROARCH
    else:
        selected = switch_emulators.setting(f'{key}_path', settings)
        spec = specs()[key]
    names = {f'{stem}.exe'.casefold() for stem in spec['binaries']}
    if key == 'xenia':
        names.update({'xenia.exe', 'xenia_canary_mousehook.exe', 'xenia_canary_netplay.exe'})
    if key == 'dolphin':
        names.add('dolphin.exe')
    pinned = PureWindowsPath(selected) if selected else None

    def matches(info):
        name = (info['name'] or '').casefold()
        path = info['exe']
        if key == 'shadps4' and name == 'shadps4qtlauncher.exe':
            return False
        if name in names:
            return True
        if not pinned:
            return False
        if path:
            return PureWindowsPath(path) == pinned
        # Hold saves conservatively. Never broaden the set of window-close
        # targets for a pinned Switch build with an unreadable path.
        return ((monitor or key in ('rpcs3', 'xenia', 'xemu', 'vita3k', 'shadps4'))
                and name == pinned.name.casefold())

    return matches


def pids(key, settings=None):
    """Fresh results only. Some callers use these PIDs to request window close."""
    import psutil
    match = _match_process(key, settings)
    return [p.info['pid'] for p in psutil.process_iter(['pid', 'name', 'exe'])
            if match(p.info)]


class WindowsProcWatch:
    """One snapshot per poll, shared by AutoSync and offline play tracking.

    A launcher may go away briefly before its replacement becomes visible.
    Require two seconds of absence before reporting the last process gone.
    Never signal a cached PID, including after PID reuse.
    """
    def __init__(self, settings):
        import threading
        self.settings = settings
        self.identity = None
        self._seen = {}
        self._lock = threading.Lock()

    def poll(self):
        import psutil
        import time
        from .proc_watch import KINDS

        with self._lock:
            kinds = (*KINDS, 'ppsspp')
            known = specs()
            matchers = {k: _match_process(k, self.settings, monitor=True)
                        for k in (*kinds, 'armsx2') if k == 'retroarch' or k in known}
            found = {key: set() for key in kinds}
            for proc in psutil.process_iter(['pid', 'name', 'exe', 'create_time']):
                info = proc.info
                for key, match in matchers.items():
                    if match(info):
                        kind = 'pcsx2' if key == 'armsx2' else key
                        created = info.get('create_time')
                        found[kind].add((info['pid'], created))

            now = time.monotonic()
            for key, processes in found.items():
                if processes:
                    self._seen[key] = (now, processes)
                elif key in self._seen and now - self._seen[key][0] >= 2:
                    del self._seen[key]
            # Only recover play time if one unambiguous process survived.
            live = [(key, pid, created) for key, (_, processes) in self._seen.items()
                    for pid, created in processes]
            self.identity = list(live[0]) if len(live) == 1 and live[0][2] else None
            return {key: key in self._seen for key in kinds}

    def holds(self, kind):
        """Keep the save guard active across a brief handoff, never return a PID."""
        import time
        with self._lock:
            seen = self._seen.get(kind)
            return seen is not None and time.monotonic() - seen[0] < 2

    @staticmethod
    def next_interval(running):
        return 1.0


def status(settings):
    rows = []
    for key, spec in specs().items():
        exe = executable(key, spec, settings)
        rows.append({'key': key, 'name': spec['name'], 'executable': exe,
                     'data_directory': '',
                     'custom_path': switch_emulators.setting(f'{key}_path', settings),
                     'custom_data_directory': switch_emulators.setting(f'{key}_data_dir', settings)})
        if key in ('pcsx2', 'armsx2'):
            from . import windows_pcsx2
            windows_pcsx2.status(rows[-1], settings)
            continue
        if key in ('rpcs3', 'xenia', 'xemu', 'vita3k', 'shadps4') and not exe:
            if rows[-1]['custom_path']:
                rows[-1]['path_error'] = True
            continue
        try:
            from . import windows_retrobat
            rows[-1]['data_directory'] = str(data_dir(key, exe, settings))
            if exe and key == 'rpcs3':
                from . import windows_rpcs3
                inst = windows_rpcs3.installation(exe, settings)
                rows[-1].update(save_directory=str(inst.drive), user=inst.user,
                                firmware_directory=str(inst.flash))
            elif exe and key == 'shadps4':
                from . import windows_shadps4
                inst = windows_shadps4.installation(exe, settings)
                rows[-1].update(user=inst.user, save_directory=str(inst.saves))
            elif exe and key == 'vita3k':
                from . import windows_vita3k
                inst = windows_vita3k.installation(exe, settings)
                rows[-1].update(user=inst.user, firmware_directory=str(inst.root / 'vs0'))
                if inst.user:
                    rows[-1]['save_directory'] = str(inst.root / 'ux0/user' / inst.user / 'savedata')
            elif exe and key == 'xemu':
                from . import windows_xemu
                inst = windows_xemu.installation(exe, settings)
                rows[-1].update(save_directory=str(inst.image.parent),
                                disk_image=str(inst.image), firmware_directory=str(inst.boot.parent))
            elif exe and key == 'xenia':
                from . import windows_xenia
                inst = windows_xenia.installation(exe, settings)
                rows[-1].update(save_directory=str(inst.content), user=inst.profile,
                                storage_directory=str(inst.storage))
            elif exe and not rows[-1]['custom_data_directory'] and key in READERS:
                folder = windows_retrobat.storage(key, exe)
                if folder:
                    rows[-1]['save_directory'] = str(folder)
        except (OSError, ValueError):
            rows[-1]['path_error'] = True
            continue
        if key == 'cemu':
            from . import windows_cemu
            windows_cemu.status(rows[-1], settings)
        elif exe and key in switch_emulators.KEYS:
            from . import eden_config, ryujinx, windows_switch
            data = Path(rows[-1]['data_directory'])
            try:
                if key == 'eden' and windows_switch.eden_root_matches(exe, data):
                    rows[-1]['save_directory'] = str(eden_config.save_root(data))
                elif key == 'ryujinx' and windows_switch.ryujinx_root_matches(exe, data):
                    rows[-1]['save_directory'] = str(data.joinpath(*ryujinx.SAVE_ROOT))
            except (OSError, ValueError):
                rows[-1]['path_error'] = True
    return rows
