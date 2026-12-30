"""Which Switch keys are the better ones, and a copy of what RomM's replace.

The rest of a BIOS sync goes by what Ludo wrote down (bios_sync.py). Most
people put their first keys and firmware in the emulator themselves, so here
the files have to answer.
"""
import os
import re
import shutil
from pathlib import Path

from . import paths

_NAME = re.compile(r'^\s*([0-9a-zA-Z_]+)\s*=\s*[0-9a-fA-F]+\s*$')
_GENERATION = re.compile(r'^master_key_([0-9a-f]{2})$')


def _names(data):
    """The names of the keys in a key file."""
    lines = data.decode('utf-8', 'replace').lstrip('\ufeff').splitlines()
    return {m.group(1).lower() for m in map(_NAME.match, lines) if m}


def is_better(new, old):
    """Do the keys ``new`` open more than ``old``? Each firmware generation
    brings a master key. For the same one, or title keys, which have none, it
    takes everything the old ones have and more."""
    new, old = _names(new), _names(old)

    def generation(names):
        return max((int(m.group(1), 16) for m in map(_GENERATION.match, names) if m), default=-1)
    if generation(new) != generation(old):
        return generation(new) > generation(old)
    return new > old


def _folder(emulator):
    folder = paths.machine_dir() / 'replaced_bios' / f'switch-{emulator}'
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def keep_keys(emulator, path):
    """A copy of a key file about to be replaced."""
    folder = _folder(emulator)
    data, n = path.read_bytes(), 0
    while True:
        copy = folder / (f'{path.name}.{n}' if n else path.name)
        if not copy.exists():
            break
        if copy.read_bytes() == data:
            return
        n += 1
    part = copy.with_name(f'.{copy.name}.part')
    part.write_bytes(data)
    os.replace(part, copy)


def keep_firmware(emulator, registered):
    """A copy of the firmware about to be replaced, in place of the last one:
    a set is 300 MB. Hard links where the disk has them, so it takes no room
    until the emulator's own files go."""
    copy = _folder(emulator) / 'firmware'
    part = copy.with_name('.firmware.part')
    shutil.rmtree(part, ignore_errors=True)

    def link(source, target):
        try:
            os.link(source, target)
        except OSError:
            shutil.copy2(source, target)
    try:
        shutil.copytree(registered, part, copy_function=link)
        shutil.rmtree(copy, ignore_errors=True)
        part.rename(copy)
    except BaseException:
        shutil.rmtree(part, ignore_errors=True)
        raise


def firmware_members(archive):
    """{NCA name: member} of a firmware archive. In a copy of Ryujinx's own
    folder each is "<id>.nca/00"."""
    members = {}
    for member in archive.infolist():
        path = Path(member.filename)
        name = path.parent.name if path.name == '00' else path.name
        if not member.is_dir() and name.lower().endswith('.nca'):
            members[name] = member
    return members


def replace_firmware(archive, members, registered, place):
    """Put a whole firmware set in place of the one in ``registered``: two
    mixed together would answer for each other, so a set that could not be
    unpacked whole leaves the old one alone. ``place(folder, name)`` is where
    the emulator wants an NCA."""
    registered = registered.resolve()
    staging = registered.with_name('registered.ludo-new')
    retired = registered.with_name('registered.ludo-old')
    if retired.exists() and not (registered.exists() and any(registered.iterdir())):
        # Killed between the two renames below: that is the set in use.
        if registered.exists():
            registered.rmdir()
        retired.rename(registered)
    shutil.rmtree(staging, ignore_errors=True)
    shutil.rmtree(retired, ignore_errors=True)
    try:
        staging.mkdir(parents=True)
        for name, member in members.items():
            target = place(staging, name)
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, open(target, 'wb') as sink:
                shutil.copyfileobj(source, sink, 1024 * 1024)
        os.sync()       # a power cut must not leave a set that only looks whole
        if registered.exists():
            registered.rename(retired)
        try:
            staging.rename(registered)
        except BaseException:
            if retired.exists():
                retired.rename(registered)
            raise
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    shutil.rmtree(retired, ignore_errors=True)
