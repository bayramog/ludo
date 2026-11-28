"""Read-only RetroArch directory resolution and recoverable artifact writes."""

import os
import re
import shutil
import tempfile
from pathlib import Path
from .installations import Capability
from .save_adapters import FileSaveAdapter, portable_member, require_idle


# Source observations, not bundled binary/version or cross-OS support claims.
# None means unknown/unsafe; () means no frontend battery file in the source.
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
    'theodore': (('thomson',), None),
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
    'ymir': (('saturn',), None),
}

_SAVE_REFUSALS = {
    'stella': 'SaveKey/AtariVox storage is not proven per-content; no shared EEPROM adapter.',
    'swanstation': 'PS1 .mcd cards require game-aware merging; shared or serial/title cards are not whole-file saves.',
    'theodore': 'Battery naming is unknown; writable floppy/tape containers have no format-aware adapter.',
    'x1': 'No frontend battery RAM in the inspected source; writable disk containers need a format-aware adapter.',
    'yabasanshiro': 'yabasanshiro/backup.bin is shared Saturn storage; no format-aware merge adapter.',
    'ymir': 'Bundled ymir/Emir backup layout and ownership are unknown; no whole-container fallback.',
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
            if core in ('stella', 'theodore', 'ymir'):
                return Capability(reason=_SAVE_REFUSALS[core])
            return Capability('unsupported', 'automated', _SAVE_REFUSALS[core])
        if not suffixes:
            return Capability('unsupported', 'automated',
                              'Inspected core source exposes no frontend battery RAM; other native storage remains unvalidated.')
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
