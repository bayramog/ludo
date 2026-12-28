"""Local Windows volumes and bounded, opt-in portable emulator discovery."""
import ctypes
import os
from pathlib import Path
import stat
import time


# Background discovery probes only these locations and named install folders.
# A user-selected tree can be much larger. Keep its work and RPC result bounded.
COMMON_ROOTS = ('', 'Emulators', 'Games', 'Games/Emulators', 'Portable',
                'PortableApps', 'RetroBat/emulators', 'RetroBat/system/emulators')
_MAX_ENTRIES = 100_000
_MAX_MATCHES = 128
_MAX_SECONDS = 8


def local_drives():
    if os.name != 'nt':
        return ()
    return _drives(ctypes.windll.kernel32)


def _drives(kernel):
    # GetLogicalDrives also lists mapped network shares and optical drives.
    mask = kernel.GetLogicalDrives()
    drives = []
    for i in range(26):
        if mask & (1 << i):
            root = f'{chr(ord("A") + i)}:\\'
            if kernel.GetDriveTypeW(root) in (2, 3):  # removable, fixed
                drives.append(Path(root))
    return tuple(drives)


def _linked(info):
    # Path.is_junction only arrived in Python 3.12. Ludo also runs on 3.11.
    return (stat.S_ISLNK(info.st_mode)
            or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def directory(path, drives):
    """Validate the volume and each component before crossing it."""
    if not path.is_absolute() or '..' in path.parts:
        return False
    if path.drive and not any(volume.drive == path.drive.upper() for volume in drives):
        return False
    try:
        # A user can pick an ordinary folder *below* a junction to a share.
        if path.drive:
            for parent in reversed(path.parents):
                if _linked(parent.lstat()):
                    return False
        info = path.lstat()
        return stat.S_ISDIR(info.st_mode) and not _linked(info)
    except (OSError, ValueError):
        return False


def regular_file(path):
    try:
        info = path.lstat()
        return stat.S_ISREG(info.st_mode) and not _linked(info)
    except (OSError, ValueError):
        return False


def scan(root, binaries):
    """Find executable names without starting them or changing the active build."""
    if not isinstance(root, (str, os.PathLike)):
        raise ValueError('Choose a local folder.')
    root = Path(root)
    if not directory(root, local_drives()):
        raise ValueError('Choose a local folder on a fixed or removable drive.')
    wanted = {f'{stem}.exe'.casefold() for stem in binaries}
    pending = [root]
    matches = []
    skipped = visited = 0
    deadline = time.monotonic() + _MAX_SECONDS
    while pending:
        folder = pending.pop()
        if time.monotonic() >= deadline:
            return matches, True, skipped
        try:
            # A queued folder may have been replaced since we visited its parent.
            if _linked(folder.lstat()):
                skipped += 1
                continue
            with os.scandir(folder) as entries:
                for entry in entries:
                    if visited >= _MAX_ENTRIES or time.monotonic() >= deadline:
                        return matches, True, skipped
                    visited += 1
                    try:
                        info = entry.stat(follow_symlinks=False)
                        if _linked(info):
                            skipped += 1
                        elif stat.S_ISDIR(info.st_mode):
                            if entry.name.casefold() not in ('$recycle.bin', 'system volume information'):
                                pending.append(Path(entry.path))
                        elif stat.S_ISREG(info.st_mode) and entry.name.casefold() in wanted:
                            matches.append(entry.path)
                            if len(matches) >= _MAX_MATCHES:
                                return matches, True, skipped
                    except OSError:
                        skipped += 1  # Removed or inaccessible since enumeration.
        except OSError:
            skipped += 1
    return matches, False, skipped
