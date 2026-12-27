"""Windows RetroArch paths, shared by detection, launch and the core downloader."""

import os
from pathlib import Path

from . import windows_emulators, windows_portable


def executable(override=''):
    """Prefer the pinned copy, installed builds and Steam before portable ones."""
    if override:
        path = Path(override)
        # A disconnected drive doesn't mean the user chose another library.
        return str(path) if path.is_file() and path.suffix.lower() == '.exe' else None
    home = Path.home()
    local = Path(os.environ.get('LOCALAPPDATA') or home / 'AppData' / 'Local')
    roots = [local / 'Programs/RetroArch', local / 'RetroArch']
    for key in ('ProgramFiles', 'ProgramFiles(x86)'):
        if base := os.environ.get(key):
            roots.append(Path(base) / 'RetroArch')
    if steam := os.environ.get('ProgramFiles(x86)'):
        roots.append(Path(steam) / 'Steam/steamapps/common/RetroArch')
    for root in roots:
        candidate = root / 'retroarch.exe'
        if candidate.is_absolute() and windows_portable.regular_file(candidate):
            return str(candidate)
    return next(windows_emulators.candidates('retroarch', windows_emulators.RETROARCH), None)


def roaming_dir():
    return Path(os.environ.get('APPDATA') or Path.home() / 'AppData/Roaming') / 'RetroArch'


def config_dir(exe, override=''):
    """A portable config belongs to its executable. Installed copies can use AppData."""
    if override:
        return Path(override)
    if not exe:
        return None
    portable = Path(exe).parent
    if (portable / 'retroarch.cfg').is_file():
        return portable
    roaming = roaming_dir()
    # os.access() on Windows checks the read-only attribute, not ACLs.
    protected = any(portable.is_relative_to(Path(base))
                    for name in ('ProgramFiles', 'ProgramFiles(x86)')
                    if (base := os.environ.get(name)))
    if protected or (roaming / 'retroarch.cfg').is_file() or not os.access(portable, os.W_OK):
        return roaming
    return portable


def resolve(raw, config, exe):
    """RetroArch's colon prefix is relative to the app, plain paths to the config.

    Strip only the leading marker. Removing colon-backslash everywhere also
    strips the drive separator in an absolute Windows path.
    """
    if raw in ('', ':', 'default'):
        return ''
    if raw.startswith((':/', ':\\')):
        root = Path(exe).parent if exe else config
        return str(root / raw[2:].lstrip('/\\')) if root else ''
    path = Path(raw).expanduser()
    return str(path if path.is_absolute() else config / path)


def core_dirs(exe, config, configured='', override=''):
    """In priority order. An explicit Ludo folder selects just that core set."""
    if override:
        return [Path(override)]
    paths = []
    if configured:
        paths.append(Path(configured))
    if config:
        paths.append(config / 'cores')
    if exe:
        paths.append(Path(exe).parent / 'cores')
    paths.append(roaming_dir() / 'cores')
    return list(dict.fromkeys(paths))


def cores(folder):
    """Runtime dependencies in the same directory are not playable cores."""
    suffix = '_libretro.dll'
    try:
        return {f.name[:-len(suffix)].lower(): str(f) for f in folder.iterdir()
                if f.name.lower().endswith(suffix) and f.is_file()}
    except OSError:
        # A removable drive may disappear between discovery and launch.
        return {}
