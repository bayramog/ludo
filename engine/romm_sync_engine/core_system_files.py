"""The data files a RetroArch core can't do without and doesn't come with.

The libretro buildbot has them as one archive per core, which RetroArch fetches
only from a menu of its own (Core System Files Downloader). A core's .info names
the archive beside the file it is needed for:

    firmware0_path = "dolphin-emu/Sys/codehandler.bin"
    firmware0_url = "Dolphin.zip"

They go in RetroArch's system folder, which can be shared: EmuDeck gives the
same one to standalone emulators, and the user keeps BIOS files in it. So only
files that are missing are added; nothing there is replaced or removed.
"""
import logging
import os
import re
import shutil
import tempfile
import threading
import time
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import quote

import requests

from .updates import ROOM, UpdateFailed, https_only

log = logging.getLogger(__name__)

URL = 'https://buildbot.libretro.com/assets/system/'
SIZE_LIMIT = 300 << 20      # of an archive, and of what it holds

_ENTRY = re.compile(r'^\s*firmware(\d+)_(path|url)\s*=\s*"([^"]*)"', re.M)
_lock = threading.Lock()


def needed(info, system_dir):
    """{archive: [files]} that a core's .info asks for and are not there."""
    entries = {}
    for number, field, value in _ENTRY.findall(info):
        entries.setdefault(number, {})[field] = value
    missing = {}
    for entry in entries.values():
        archive, path = entry.get('url', ''), entry.get('path', '')
        if (_is_archive(archive) and _is_inside(path)
                and not _is_there(Path(system_dir) / path)):
            missing.setdefault(archive, []).append(path)
    return missing


def add(archive, files, system_dir, timeout):
    """Download ``archive`` and add what is missing of it to ``system_dir``.
    ``files``, the ones that tell it is there, go last: stopped half-way, it is
    done again. Raises when it can't be."""
    system_dir = Path(system_dir)
    deadline = time.monotonic() + timeout
    if not _lock.acquire(timeout=timeout):
        raise UpdateFailed('', 'another download of system files is not over')
    try:
        if all(_is_there(system_dir / f) for f in files):
            return              # by whoever had the lock
        _check_folders({(system_dir / f).parent for f in files}, system_dir)
        # Not in /tmp, small and in memory on a Deck.
        with tempfile.TemporaryFile(dir=system_dir) as got:
            _download(URL + quote(archive), got, deadline)
            with zipfile.ZipFile(got) as z:
                _unpack(z, files, system_dir)
    finally:
        _lock.release()


def _is_there(path):
    """Empty is what a power cut can leave of a file."""
    try:
        return path.is_symlink() or not path.is_file() and path.exists() or path.stat().st_size > 0
    except OSError:
        return False


def _check_folders(folders, system_dir):
    """A link to a standalone emulator's own files is not ours to fill."""
    root = system_dir.resolve()
    for folder in folders:
        if not folder.resolve().is_relative_to(root):
            raise UpdateFailed('', f'{folder} leads out of {system_dir}')


def _is_archive(name):
    return name.endswith('.zip') and '/' not in name and '\\' not in name


def _is_inside(name):
    path = PurePosixPath(name)
    return bool(path.parts) and not (path.is_absolute() or '..' in path.parts
                                     or '\\' in name or ':' in name)


def _download(url, file, deadline):
    with requests.get(url, stream=True, timeout=(5, 10)) as r:
        r.raise_for_status()
        https_only(r)
        size = 0
        for chunk in r.iter_content(1 << 13):
            size += len(chunk)
            if size > SIZE_LIMIT:
                raise UpdateFailed('damaged', f'{url} is too big')
            if time.monotonic() > deadline:
                raise requests.Timeout(f'{url} takes too long')
            file.write(chunk)


def _unpack(z, files, system_dir):
    members = [m for m in z.infolist() if not m.is_dir()]
    names = {m.filename for m in members}
    if not all(f in names for f in files):
        raise UpdateFailed('damaged', f'the archive lacks {files}')
    if not all(map(_is_inside, names)):
        raise UpdateFailed('damaged', 'the archive has files that lead out of the folder')
    total = sum(m.file_size for m in members)
    if total > SIZE_LIMIT:
        raise UpdateFailed('damaged', 'the archive holds too much')
    if shutil.disk_usage(system_dir).free < total + ROOM:
        raise UpdateFailed('space', 'Not enough free space')
    folders = {(system_dir / m.filename).parent for m in members}
    _check_folders(folders, system_dir)
    for folder in folders:
        folder.mkdir(parents=True, exist_ok=True)
    added, synced = 0, False
    for member in sorted(members, key=lambda m: m.filename in files):
        target = system_dir / member.filename
        if not _is_there(target):
            if member.filename in files and not synced:
                # On the disk before what says they are there.
                getattr(os, 'sync', lambda: None)()
                synced = True
            part = target.with_name(f'.{target.name}.{os.getpid()}.ludo-part')
            try:
                with z.open(member) as src, open(part, 'wb') as out:
                    shutil.copyfileobj(src, out, 1 << 20)
                    if member.filename in files:
                        out.flush()
                        os.fsync(out.fileno())
                os.replace(part, target)
            finally:
                part.unlink(missing_ok=True)
            added += 1
    log.info("[SYSTEM-FILES] added %d of %d files to %s", added, len(members), system_dir)
