"""Windows RetroArch paths, shared by detection, launch and the core downloader."""

import os
import shutil
from pathlib import Path


def executable(override=''):
    """Prefer the selected binary, then the per-user install and Steam."""
    if override:
        path = Path(override)
        if path.is_file() and path.suffix.lower() == '.exe':
            return str(path)
    local = Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData/Local')
    programs = Path(os.environ.get('ProgramFiles') or r'C:\Program Files')
    x86 = Path(os.environ.get('ProgramFiles(x86)') or r'C:\Program Files (x86)')
    for root in (local / 'Programs/RetroArch', local / 'RetroArch', programs / 'RetroArch',
                 x86 / 'RetroArch', Path(r'C:\RetroArch-Win64'),
                 x86 / 'Steam/steamapps/common/RetroArch'):
        candidate = root / 'retroarch.exe'
        if candidate.is_file():
            return str(candidate)
    return shutil.which('retroarch.exe')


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
