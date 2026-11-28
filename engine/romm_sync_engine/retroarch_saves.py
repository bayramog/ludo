"""Read-only RetroArch directory resolution and recoverable artifact writes."""

import os
import re
import shutil
import tempfile
from pathlib import Path
from .installations import Capability
from .save_adapters import portable_member, require_idle


# Source observations, not installed binary versions or cross-OS compatibility.
# See docs/windows/retroarch-core-evidence.md and status/CORE-*.md.
CORE_INFO_REVISION = 'eac3a2784d428444aa2bd472039b5c5540141af1'
CORE_EVIDENCE = {
    '81': {'systems': ('zx81',), 'savestate': 'true', 'libretro_saves': 'false'},
    'DoubleCherryGB': {
        'systems': ('gb', 'gb2players', 'gbc', 'gbc2players'),
        'savestate': 'true', 'libretro_saves': 'true',
    },
    'a5200': {'systems': ('atari5200',), 'savestate': 'true', 'libretro_saves': None},
    'amiarcadia': {
        'systems': ('arcadia', 'vc4000'), 'savestate': 'true', 'libretro_saves': None,
    },
    'amiberry': {
        'systems': ('amiga1200', 'amiga4000', 'amiga500', 'amigacd32', 'amigacdtv'),
        'savestate': 'true', 'libretro_saves': None,
    },
    'applewin': {'systems': ('apple2',), 'savestate': 'true', 'libretro_saves': 'true'},
    'ardens': {'systems': ('arduboy',), 'savestate': 'true', 'libretro_saves': None},
    'arduous': {'systems': ('arduboy',), 'savestate': 'false', 'libretro_saves': None},
    'atari800': {
        'systems': ('atari5200', 'atari800'), 'savestate': 'true', 'libretro_saves': 'false',
    },
    'azahar': {'systems': ('3ds',), 'savestate': 'true', 'libretro_saves': 'true'},
    'b2': {'systems': ('bbcmicro',), 'savestate': 'false', 'libretro_saves': 'false'},
    'bk': {'systems': ('bk',), 'savestate': 'serialized', 'libretro_saves': 'false'},
    'bluemsx': {
        'systems': ('colecovision', 'msx1', 'msx2', 'msx2+', 'msxturbor', 'spectravideo'),
        'savestate': 'true', 'libretro_saves': 'false',
    },
    'bsnes': {
        'systems': ('gb', 'sgb-msu1', 'snes', 'snes-msu1', 'sufami'),
        'savestate': 'true', 'libretro_saves': 'true',
        'save_formats': {
            'gb': {'battery': 'srm', 'rtc': 'rtc'},
            'snes': {'battery': 'srm', 'rtc': 'rtc'},
            'snes-msu1': {'battery': 'srm', 'rtc': 'rtc'},
        },
    },
    'bsnes-jg': {'systems': ('snes',), 'savestate': 'true', 'libretro_saves': 'true'},
    'bsnes_hd_beta': {
        'systems': ('sgb-msu1', 'snes', 'snes-msu1'),
        'savestate': 'true', 'libretro_saves': 'true',
    },
    'cap32': {
        'systems': ('amstradcpc', 'gx4000'), 'savestate': 'true', 'libretro_saves': 'true',
    },
    'crocods': {
        'systems': ('amstradcpc',), 'savestate': 'true', 'libretro_saves': 'false',
    },
    'desmume': {
        'systems': ('nds',), 'savestate': 'true', 'libretro_saves': 'true',
        'save_formats': {'nds': {'battery': 'dsv'}},
    },
    'desmume2015': {'systems': ('nds',), 'savestate': 'true', 'libretro_saves': 'true'},
    'dice': {'systems': ('dice',), 'savestate': 'false', 'libretro_saves': None},
    'dolphin': {
        'systems': ('gamecube', 'triforce', 'wii'), 'unmanifested': ('triforce',),
        'savestate': 'true', 'libretro_saves': 'true',
    },
    'dosbox_pure': {'systems': ('dos',), 'savestate': 'true', 'libretro_saves': 'true'},
    'emuscv': {'systems': ('scv',), 'savestate': 'true', 'libretro_saves': 'false'},
    'ep128emu_core': {
        'systems': ('enterprise',), 'savestate': 'true', 'libretro_saves': 'true',
    },
}


def core_capability(core, system, kind, slot):
    """Report the evidenced naming contract, never native/playable support."""
    row = CORE_EVIDENCE.get(core)
    if row is None or system not in row['systems']:
        return Capability(reason=f'No researched libretro assignment for {core}/{system}')
    if system in row.get('unmanifested', ()):
        return Capability(reason=f'{core}/{system} is absent from the pinned libretro manifest')
    if kind == 'state':
        value = row['savestate']
        if value == 'false':
            return Capability('unsupported', 'automated',
                              f'{core} core-info reports savestate=false; '
                              'the installed binary is not validated')
        if value != 'true':
            return Capability(reason=f'{core} savestate metadata is missing or malformed')
        return Capability('available', 'automated',
                          'RetroArch state naming only; native load/compatibility is open')
    if kind == 'save':
        formats = row.get('save_formats', {}).get(system, {})
        if slot in formats:
            return Capability('available', 'automated',
                              'Documented per-content filename only; native loading is open')
        return Capability(reason=f'{core}/{system}: no evidenced exclusive {slot} save format '
                          f"(core-info libretro_saves={row['libretro_saves']!r}); "
                          'shared cards, disks, NAND and containers need a format-aware adapter')
    raise ValueError(f'Invalid artifact kind: {kind}')


def state_filename(base_name, slot, *, strict=False):
    """Preserve legacy slot aliases; installation-bound callers reject unknowns."""
    if slot in ('auto', 'autosave'):
        return f'{base_name}.state.auto'
    if str(slot).isdigit():
        return f'{base_name}.state{slot}' if int(slot) else f'{base_name}.state'
    match = re.fullmatch(r'slot(\d+)', slot)
    if match:
        if strict and int(match[1]) == 0:
            return f'{base_name}.state'
        return f'{base_name}.state{match[1]}'
    if strict and slot != 'quicksave':
        raise ValueError(f'Unknown RetroArch state slot: {slot}')
    return f'{base_name}.state'


def read_config(path, seen=()):
    path = Path(path)
    identity = path.resolve()
    if identity in seen:
        raise ValueError(f"Recursive RetroArch config include: {path}")
    values, includes = {}, []
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        include = re.fullmatch(r'\s*#include\s+"([^"]+)"\s*', line)
        if include:
            includes.append(path.parent / include[1])
            continue
        match = re.fullmatch(r'\s*(\w+)\s*=\s*(?:"([^"]*)"|([^#\s]+))\s*(?:#.*)?', line)
        if match:
            values.setdefault(match[1], match[2] if match[2] is not None else match[3])
    # Includes are read-only fallback entries in libretro-common/config_file.c.
    for include in includes:
        for key, value in read_config(include, (*seen, identity)).items():
            values.setdefault(key, value)
    return values


def expand_path(value, application_dir, home, working_dir):
    """Expand RetroArch's :/ (application) and ~/ tokens, not shell variables.

    The path flavor is supplied by the caller, permitting Windows drive/UNC
    fixture checks on a non-Windows host without touching those paths.
    """
    if value.startswith((':/', ':\\')):
        if application_dir is None:
            raise ValueError('RetroArch application directory is unknown for :/ path')
        return application_dir / value[2:]
    if value.startswith(('~/', '~\\')):
        return home / value[2:]
    path = type(working_dir)(value)
    if path.drive and not path.is_absolute():
        raise ValueError(f"Ambiguous drive-relative RetroArch path: {value}")
    return path if path.is_absolute() else working_dir / path


def effective_directories(config_file, content_path, core_name, defaults,
                          application_dir=None, session=None, *, append_configs=(),
                          home=None, working_dir=None):
    """Resolve base -> core -> content-directory -> game -> session settings.

    Non-directory roots are refused rather than redirected to an unrelated
    installation. Directory creation belongs to the restore caller.
    """
    config_file, content = Path(config_file), Path(content_path)
    values = read_config(config_file)
    for append in append_configs:
        values.update(read_config(append))
    home = Path.home() if home is None else Path(home)
    cwd = Path.cwd() if working_dir is None else Path(working_dir)
    if core_name and values.get('auto_overrides_enable', 'true').lower() not in ('false', '0'):
        root = values.get('rgui_config_directory', '')
        override_dir = (expand_path(root, application_dir, home, cwd)
                        if root and root != 'default' else config_file.parent / 'config')
        folder = override_dir / core_name
        for name in (core_name, content.parent.name, content.stem):
            override = folder / f'{name}.cfg'
            if override.is_file():
                values.update(read_config(override))
    values.update(session or {})
    result = {}
    for kind, key, token in (('saves', 'savefile_directory', 'savefiles'),
                             ('states', 'savestate_directory', 'savestates')):
        raw = values.get(key, '')
        base = (expand_path(raw, application_dir, home, cwd)
                if raw and raw != 'default' else defaults.get(kind))
        if values.get(f'{token}_in_content_dir', 'false').lower() in ('true', '1'):
            base = content.parent
        if base is None:
            continue
        base = Path(base)
        if base.exists() and not base.is_dir():
            raise ValueError(f"RetroArch {key} is not a directory: {base}")
        if core_name:
            if values.get(f'sort_{token}_by_content_enable', 'false').lower() in ('true', '1'):
                base /= content.parent.name
            if values.get(f'sort_{token}_enable', 'false').lower() in ('true', '1'):
                base /= core_name
        result[kind] = base
    return result


def resolve_core_artifacts(profile, context, identity, *, config_file,
                           core_name, exclusive=False, subsystem=False,
                           append_configs=(), session=None, home=None,
                           working_dir=None):
    """Resolve an opt-in F3 artifact from explicit F2/F3 launch identity.

    The launcher must supply its generated config, appendconfigs, working
    directory and actual library name. No RetroBat template or profile root
    substitutes for a missing effective runtime directory.
    """
    profile.require_connected()
    if (profile.frontend != 'retrobat' or context.emulator != 'libretro'
            or identity.installation_id != profile.id
            or identity.runtime != 'retroarch' or identity.core != context.core):
        raise ValueError('Artifact does not match the selected RetroBat libretro installation')
    content = Path(context.rom)
    roms = Path(profile.roms)
    if not content.is_absolute() or not roms.is_absolute():
        raise ValueError('Core artifacts require native absolute content paths')
    member = portable_member(identity.member)
    if content.resolve(strict=True) != roms.joinpath(*member.parts).resolve():
        raise ValueError('Artifact member differs from the exact launched content')
    if not exclusive or subsystem:
        raise NotImplementedError('Shared storage and subsystem/member sets require '
                                  'a format-aware adapter; whole-file fallback is refused')
    portable_member(core_name)
    if '/' in core_name:
        raise ValueError('The actual core library name must be one path component')
    config_file = Path(config_file)
    application_dir = Path(profile.root) / 'emulators' / 'retroarch'
    if (not config_file.is_absolute()
            or not config_file.resolve(strict=True).is_relative_to(
                application_dir.resolve(strict=True))):
        raise ValueError('Generated RetroArch config must belong to the selected installation')
    capability = core_capability(context.core, context.system, identity.kind, identity.slot)
    if capability.state != 'available':
        raise NotImplementedError(capability.reason)
    if identity.kind == 'state':
        if identity.format != 'retroarch-state':
            raise ValueError('Unknown RetroArch state format')
        name = state_filename(content.stem, identity.slot, strict=True)
        kind = 'states'
    else:
        extension = CORE_EVIDENCE[context.core]['save_formats'][context.system][identity.slot]
        if identity.format != extension:
            raise ValueError('Artifact format does not match the documented save extension')
        name, kind = f'{content.stem}.{extension}', 'saves'
    portable_member(name)
    if working_dir is None or home is None:
        raise ValueError('The launch working directory and home must be explicit')
    if not Path(working_dir).is_absolute() or not Path(home).is_absolute():
        raise ValueError('The launch working directory and home must be absolute')
    if any(not Path(path).is_absolute() for path in append_configs):
        raise ValueError('Append configs must be explicit absolute launch paths')
    directories = effective_directories(
        config_file, content, core_name, {}, application_dir, session,
        append_configs=append_configs, home=home, working_dir=working_dir)
    if kind not in directories:
        raise NotImplementedError(f'Effective RetroArch {kind} directory is unknown; '
                                  'provide the generated launch configuration')
    destination = directories[kind] / name
    result = {'payload': destination}
    if identity.kind == 'state':
        result['thumbnail'] = destination.with_name(destination.name + '.png')
    return result


def replace_artifacts(artifacts, backup=False, overwrite=True, writing=lambda: False):
    """Stage every byte before replacement; roll back a failed paired write.

    Each rename is atomic, but a state and its PNG are not a filesystem
    transaction. Recovery copies remain available if rollback itself fails.
    None removes an obsolete artifact; overwrite=False exclusively creates
    copies. Failed rollback retains the staging directories with originals.
    """
    destinations = [Path(p) for p in artifacts]
    if not destinations:
        return
    require_idle(writing)
    for dest in destinations:
        dest.parent.mkdir(parents=True, exist_ok=True)
    folders, staged, originals, written = {}, {}, {}, []
    keep_recovery = False
    try:
        for i, (dest, data) in enumerate(zip(destinations, artifacts.values())):
            if dest.parent not in folders:
                folders[dest.parent] = Path(tempfile.mkdtemp(
                    prefix='.ludo-restore-', dir=dest.parent))
            stage = folders[dest.parent]
            if dest.exists():
                if not overwrite:
                    raise FileExistsError(f"Restore copy already exists: {dest}")
                originals[dest] = stage / f'{i}.original'
                shutil.copy2(dest, originals[dest])
            if data is not None:
                staged[dest] = stage / f'{i}.new'
                with staged[dest].open('wb') as f:
                    f.write(data)
                    f.flush()
                    os.fsync(f.fileno())
                if dest in originals:
                    shutil.copymode(originals[dest], staged[dest])
        if backup:
            for dest, original in originals.items():
                # Never overwrite a previous recovery copy.
                with tempfile.NamedTemporaryFile(prefix=dest.name[:30] + '.local-',
                                                 dir=dest.parent, delete=False) as f:
                    recovery = Path(f.name)
                shutil.copy2(original, recovery)
        try:
            require_idle(writing)
            for dest, data in zip(destinations, artifacts.values()):
                if data is None:
                    if not overwrite:
                        continue
                    dest.unlink(missing_ok=True)
                elif not overwrite:
                    if os.name == 'nt':
                        # Windows rename refuses an existing destination, even on FAT.
                        os.rename(staged[dest], dest)
                    else:
                        os.link(staged[dest], dest)
                else:
                    os.replace(staged[dest], dest)
                written.append(dest)
        except OSError as write_error:
            failures = []
            for dest in reversed(written):
                try:
                    if dest in originals:
                        os.replace(originals[dest], dest)
                    else:
                        dest.unlink(missing_ok=True)
                except OSError as error:
                    failures.append(f"{dest}: {error}; original: {originals.get(dest)}")
            if failures:
                keep_recovery = True
                raise OSError("Restore rollback failed; retained recovery directories "
                              f"{list(folders.values())}: {'; '.join(failures)}") from write_error
            raise
    finally:
        if not keep_recovery:
            for folder in folders.values():
                shutil.rmtree(folder)
