"""Read-only RetroArch directory resolution and recoverable artifact writes."""

import os
import re
from pathlib import Path
from .installations import Capability
from .save_adapters import portable_member, replace_artifacts


# Source observations, not installed binary versions or cross-OS compatibility.
# See docs/windows/retroarch-core-evidence.md and status/CORE-*.md.
CORE_INFO_REVISION = 'eac3a2784d428444aa2bd472039b5c5540141af1'
CORE_EVIDENCE = {
    '81': {'systems': ('zx81',), 'savestate': 'true', 'libretro_saves': 'false'},
    'DoubleCherryGB': {
        'systems': ('gb', 'gb2players', 'gbc', 'gbc2players'),
        'unresolved_members': ('gb2players', 'gbc2players'),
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
    'ardens': {
        'systems': ('arduboy',), 'savestate': 'true', 'libretro_saves': None,
        'save_refusal': 'Ardens uses ardens_<game_hash>.save for EEPROM/FX data; '
                        'the runtime game hash and container ownership are unproven',
    },
    'arduous': {
        'systems': ('arduboy',), 'savestate': 'true', 'libretro_saves': None,
        'core_info_savestate': 'false',
        'state_source': 'https://github.com/libretro/arduous/blob/'
                        '831b83e67ad46e8c86b8165649ff81bc6fc6c157/src/arduous/arduous.cpp',
        'save_formats': {'arduboy': {'battery': 'srm'}},
    },
    'atari800': {
        'systems': ('atari5200', 'atari800'), 'savestate': 'true', 'libretro_saves': 'false',
    },
    'azahar': {'systems': ('3ds',), 'savestate': 'true', 'libretro_saves': 'true'},
    'b2': {'systems': ('bbcmicro',), 'savestate': 'false', 'libretro_saves': 'false'},
    'bk': {
        'systems': ('bk',), 'savestate': 'true', 'libretro_saves': 'false',
        'core_info_savestate': 'serialized',
        'state_source': 'https://github.com/libretro/bk-emulator/blob/'
                        '92042a753289cedf05e7e6bd8e75849f83e48966/libretro.c#L863-L882',
        'save_refusal': 'BK exports concatenated floppy buffers as SAVE_RAM; '
                        'disk/member ownership requires a format-aware adapter',
    },
    'bluemsx': {
        'systems': ('colecovision', 'msx1', 'msx2', 'msx2+', 'msxturbor', 'spectravideo'),
        'savestate': 'true', 'libretro_saves': 'false',
    },
    'bsnes': {
        'systems': ('gb', 'sgb-msu1', 'snes', 'snes-msu1', 'sufami'),
        'unresolved_members': ('sgb-msu1', 'sufami'),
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
        'unresolved_members': ('sgb-msu1',),
        'savestate': 'true', 'libretro_saves': 'true',
        'save_formats': {
            'snes': {'battery': 'srm'},
            'snes-msu1': {'battery': 'srm'},
        },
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
    if system in row.get('unresolved_members', ()):
        return Capability(reason=f'{core}/{system}: unresolved linked/subsystem member set '
                          'requires a format-aware adapter')
    if kind == 'state':
        value = row['savestate']
        if value == 'false':
            return Capability('unsupported', 'automated',
                              f'{core} core-info reports savestate=false; '
                              'the installed binary is not validated')
        if value != 'true':
            return Capability(reason=f'{core} savestate metadata is missing or malformed')
        return Capability('available', 'automated',
                          'Source-evidenced RetroArch state naming only; '
                          'native load/compatibility is open')
    if kind == 'save':
        formats = row.get('save_formats', {}).get(system, {})
        if slot in formats:
            return Capability('available', 'automated',
                              'Documented per-content filename only; native loading is open')
        if 'save_refusal' in row:
            return Capability(reason=row['save_refusal'])
        return Capability(reason=f'{core}/{system}: no evidenced exclusive {slot} save format '
                          f"(core-info libretro_saves={row['libretro_saves']!r}); "
                          'shared cards, disks, NAND and containers need a format-aware adapter')
    raise ValueError(f'Invalid artifact kind: {kind}')


def state_filename(base_name, slot, *, strict=False):
    """Preserve legacy slot aliases; installation-bound callers reject unknowns."""
    if strict:
        if slot in ('auto', 'autosave'):
            return f'{base_name}.state.auto'
        if slot == 'quicksave':
            return f'{base_name}.state'
        match = re.fullmatch(r'(?:slot)?([0-9]+)', slot)
        if not match:
            raise ValueError(f'Unknown RetroArch state slot: {slot}')
        number = int(match[1])
        return f'{base_name}.state{number}' if number else f'{base_name}.state'
    if slot in ('auto', 'autosave'):
        return f'{base_name}.state.auto'
    if str(slot).isdigit():
        return f'{base_name}.state{slot}' if int(slot) else f'{base_name}.state'
    match = re.fullmatch(r'slot(\d+)', slot)
    if match:
        return f'{base_name}.state{match[1]}'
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


def _raise_scan_error(error):
    raise error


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
    if (not content.resolve().is_relative_to(roms.resolve())
            or any(path.is_symlink() for path in (content, *content.parents)
                   if path == roms or roms in path.parents)):
        raise ValueError('Artifact content must not escape or alias the selected ROM root')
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
    if any(path.is_symlink() for path in (destination, *destination.parents)):
        raise ValueError('Artifact destination must not alias shared storage through symlinks')
    for folder, subfolders, files in os.walk(roms, onerror=_raise_scan_error):
        if any((Path(folder) / child).is_symlink() for child in subfolders):
            raise NotImplementedError('Linked ROM directories prevent exclusive '
                                      'artifact ownership verification')
        for filename in files:
            other = Path(folder) / filename
            if other == content or other.stem.casefold() != content.stem.casefold():
                continue
            other_directories = effective_directories(
                config_file, other, core_name, {}, application_dir, session,
                append_configs=append_configs, home=home, working_dir=working_dir)
            other_directory = other_directories.get(kind)
            if (other_directory is not None
                    and str(other_directory.resolve()).casefold()
                    == str(directories[kind].resolve()).casefold()):
                raise NotImplementedError('Same-stem content shares the effective artifact '
                                          'directory; exclusive ownership is unproven')
    result = {'payload': destination}
    if identity.kind == 'state':
        result['thumbnail'] = destination.with_name(destination.name + '.png')
    return result
