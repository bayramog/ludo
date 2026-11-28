"""Read-only RetroArch directory resolution and recoverable artifact writes."""

import os
import re
from pathlib import Path
from .installations import Capability
from .save_adapters import FileSaveAdapter, _is_link, portable_member, replace_artifacts


# Source observations, not bundled binary/version or cross-OS support claims.
# None means unknown/unsafe; () means no evidenced frontend battery file.
# Provenance and exceptions: docs/windows/status/CORE-*.md.
CORE_SAVE_LAYOUTS = {
    'sameboy': (('gb', 'gb2players', 'gbc', 'gbc2players'), ('.srm', '.rtc')),
    'sameduck': (('megaduck',), ()),
    'snes9x': (('satellaview', 'snes', 'snes-msu1', 'sufami'), ('.srm',)),
    'snes9x2005': (('snes',), ('.srm',)),
    'stella': (('atari2600',), None),
    'stella2014': (('atari2600', 'atari5200'), ()),
    'supermodel': (('model3',), ('.srm',)),
    'swanstation': (('psx',), None),
    'tgbdual': (('gb', 'gb2players', 'gbc', 'gbc2players'), ('.srm', '.rtc')),
    'theodore': (('thomson',), ()),
    'uzem': (('uzebox',), ('.srm',)),
    'vecx': (('vectrex',), ()),
    'vice_x128': (('c128',), None),
    'vice_x64': (('c64',), None),
    'vice_x64sc': (('c64',), None),
    'vice_xpet': (('pet',), None),
    'vice_xplus4': (('c16', 'cplus4'), None),
    'vice_xvic': (('c20',), None),
    'virtualjaguar': (('jaguar', 'jaguarcd'), ('.srm',)),
    'x1': (('x1',), None),
    'yabasanshiro': (('saturn',), None),
    'ymir': (('saturn',), ('.srm',)),
}

_CONTENT_COMPANIONS = {
    'snes9x': frozenset(('.msu', '.pcm')),
    'ymir': frozenset(('.bin',)),
}

_SAVE_REFUSALS = {
    'stella': 'Shared CWD/nvram/savekey_eeprom.dat and CWD/nvram/atarivox_eeprom.dat need format-aware ownership; no whole-file adapter.',
    'swanstation': 'PS1 .mcd cards require game-aware merging; shared or serial/title cards are not whole-file saves.',
    'theodore': 'No frontend battery RAM in the inspected source; writable media and CWD/thomson-printer.txt need format-aware ownership.',
    'x1': 'No frontend battery RAM in the inspected source; writable disk containers need a format-aware adapter.',
    'yabasanshiro': 'yabasanshiro/backup.bin is shared Saturn storage; no format-aware merge adapter.',
}


def core_artifact_capability(core, system, kind, core_options=None, subsystem=''):
    """Gate only the researched per-content artifact seam, not a runtime."""
    if kind not in ('save', 'state'):
        raise ValueError('RetroArch artifact kind must be save or state')
    layout = CORE_SAVE_LAYOUTS.get(core)
    if layout is None or system not in layout[0]:
        return Capability(reason='Core/system pair has no researched layout.')
    if core == 'stella2014' and system == 'atari5200':
        return Capability(reason='Manifest lists Atari 5200, but Stella 2014 documents Atari 2600 only.')
    if subsystem or system in ('gb2players', 'gbc2players'):
        return Capability(reason='Linked/subsystem content needs every cart member identity; single-member restore refused.')
    options = core_options or {}
    for candidate, key in (('sameboy', 'sameboy_dual'), ('tgbdual', 'tgbdual_gblink_enable')):
        if core == candidate and options.get(key) != 'disabled':
            return Capability(reason=f'Effective {key}=disabled must be established before single-cart sync.')
    if kind == 'save':
        if core.startswith('vice_'):
            return Capability('unsupported', 'automated',
                              'VICE work disks, printer output, save disks and .nvr need format-aware ownership; no bulk copy.')
        if core == 'virtualjaguar' and system == 'jaguarcd':
            return Capability(reason='Bundled Jaguar CD Memory Track/EEPROM layout needs version-specific evidence.')
        suffixes = layout[1]
        if suffixes is None:
            return Capability('unsupported', 'automated', _SAVE_REFUSALS[core])
        if not suffixes:
            return Capability('unsupported', 'automated',
                              _SAVE_REFUSALS.get(core,
                                  'No evidenced frontend battery file at the cited revision; other native storage remains unvalidated.'))
    return Capability('available', 'automated',
                      'Per-content naming/byte fixtures only; installed versions and live Windows/Linux loads remain open.')


def core_artifact_adapter(profile, context, identity, config_file, writing, *,
                          library_name, core_options=None, subsystem='',
                          session=None, application_dir=None, working_dir=None):
    """Bind a researched filename to the existing F3 versioned file adapter.

    Callers supply the generated config and actual core library_name, never a
    title-cased manifest ID or guessed RetroBat defaults. This opt-in seam does
    not enable the currently unavailable installation runtime adapter.
    """
    profile.require_connected()
    if profile.frontend != 'retrobat' or context.emulator != 'libretro':
        raise ValueError('An explicitly selected RetroBat libretro launch is required')
    if (identity.installation_id != profile.id or identity.core != context.core
            or identity.runtime != 'retroarch'):
        raise ValueError('Save identity does not match the selected installation/runtime/core')
    root = Path(profile.root).resolve()
    config = Path(config_file)
    app = Path(application_dir) if application_dir is not None else None
    if (not config.is_absolute() or not config.is_file()
            or not config.resolve().is_relative_to(root)
            or app is None or not app.is_absolute() or not app.is_dir()
            or not app.resolve().is_relative_to(root)):
        raise ValueError('RetroArch config/application directory must belong to the selected installation')
    content = Path(context.rom)
    member = portable_member(identity.member)
    if member.parts[0] != context.system:
        raise ValueError('Save member system does not match the selected launch')
    if not content.is_absolute() or not content.is_file():
        raise ValueError('An existing absolute launch content file is required')
    try:
        expected = Path(profile.roms).joinpath(*member.parts).resolve(strict=True)
    except FileNotFoundError as error:
        raise ValueError('Save member does not identify selected launch content') from error
    if (content.resolve() != expected
            or not expected.is_relative_to(Path(profile.roms).resolve())):
        raise ValueError('Save member does not identify selected launch content')
    if content.suffix.lower() in ('.zip', '.7z', '.gz'):
        raise NotImplementedError('Archive launch member is unresolved; filename attribution refused')
    portable_member(library_name)
    if '/' in library_name:
        raise ValueError('RetroArch library name must be one component')
    capability = core_artifact_capability(
        context.core, context.system, identity.kind, core_options, subsystem)
    if capability.state != 'available':
        raise NotImplementedError(capability.reason)
    if identity.kind == 'save':
        suffixes = CORE_SAVE_LAYOUTS[context.core][1]
        suffix = '.' + identity.slot
        if suffix not in suffixes or identity.format != f'retroarch{suffix}':
            raise ValueError('Unknown battery part or format for selected core')
        directory = 'saves'
    else:
        if identity.format != 'retroarch.state':
            raise ValueError('Unknown RetroArch state format')
        if identity.slot == 'quicksave':
            suffix = '.state'
        elif identity.slot == 'auto':
            suffix = '.state.auto'
        elif re.fullmatch(r'slot[1-9][0-9]*', identity.slot):
            suffix = '.state' + identity.slot[4:]
        else:
            raise ValueError('Unknown RetroArch state slot')
        directory = 'states'
    roots = effective_directories(config, content, library_name, {},
                                  application_dir, session, working_dir=working_dir)
    if directory not in roots:
        raise ValueError(f'Effective RetroArch {directory} directory is unknown')
    path = roots[directory] / (content.stem + suffix)
    portable_member(path.name)
    trusted = Path(profile.root)
    for parent in (path, *path.parents):
        if parent == trusted or parent in trusted.parents:
            break
        if _is_link(parent):
            raise ValueError('Aliased save destination has no exclusive ownership')
    system_root = Path(profile.roms) / context.system
    # A shared custom root can also collide with another system's basename.
    declared = Path(profile.saves if directory == 'saves' else profile.states) / context.system
    scoped = path.parent.resolve().is_relative_to(declared.resolve())
    search_root = system_root if scoped else Path(profile.roms)

    def scan_error(error):
        raise error

    for folder, directories, files in os.walk(search_root, onerror=scan_error):
        if any(_is_link(Path(folder) / name) for name in directories):
            raise NotImplementedError('Aliased content directory prevents exclusive artifact attribution')
        for name in files:
            candidate = Path(folder) / name
            if (candidate == Path(profile.roms).joinpath(*member.parts)
                    or candidate.suffix.casefold() in _CONTENT_COMPANIONS.get(context.core, ())
                    or candidate.stem.casefold() != content.stem.casefold()):
                continue
            candidate_roots = effective_directories(
                config, candidate, library_name, {}, application_dir, session,
                working_dir=working_dir)
            other_root = candidate_roots.get(directory)
            if (other_root is not None
                    and str(other_root.resolve()).casefold() == str(path.parent.resolve()).casefold()):
                raise NotImplementedError('Multiple content members share this artifact basename; exclusive restore refused')
    return FileSaveAdapter(identity, path, writing, exclusive=True)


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
                          application_dir=None, session=None, *, working_dir=None):
    """Resolve base -> core -> content-directory -> game -> session settings.

    Non-directory roots are refused rather than redirected to an unrelated
    installation. Directory creation belongs to the restore caller.
    """
    config_file, content = Path(config_file), Path(content_path)
    values = read_config(config_file)
    home, cwd = Path.home(), Path(working_dir) if working_dir is not None else Path.cwd()
    if not cwd.is_absolute():
        raise ValueError('RetroArch launch working directory must be absolute')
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
