"""Read-only RetroArch directory resolution and recoverable artifact writes."""

import os
import re
import shutil
import tempfile
from pathlib import Path
from .save_adapters import portable_member, require_idle


# Library names select RetroArch's override/sorting folders, not manifest IDs.
# None is deliberately not an empty list: the save layout is not established.
CORE_LAYOUTS = {
    'mesen': ('Mesen', ('fds', 'nes'), ('.srm',), True),
    'mesen-s': ('Mesen-S', ('gb', 'satellaview', 'sgb', 'snes', 'snes-msu1'), ('.srm',), True),
    'mgba': ('mGBA', ('gba', 'sgb'), ('.srm',), True),
    'mupen64plus_next': ('Mupen64Plus-Next', ('n64', 'n64dd'), ('.srm',), True),
    'nekop2': ('Neko Project II', ('pc98',), None, True),
    'neocd': ('NeoCD', ('neogeocd',), None, True),
    'nestopia': ('Nestopia', ('fds', 'nes'), ('.srm',), True),
    'noods': ('NooDS', ('nds',), ('.sav',), True),
    'np2kai': ('Neko Project II kai', ('pc98',), None, True),
    'o2em': ('O2EM', ('odyssey2',), (), True),
    'opera': ('Opera', ('3do',), ('.srm',), True),
    'parallel_n64': ('ParaLLEl N64', ('n64', 'n64dd'), None, True),
    'pcsx2': ('pcsx2', ('ps2',), None, True),
    'pcsx_rearmed': ('PCSX-ReARMed', ('psx',), None, True),
    'pd777': ('PD777', ('cassettevision',), (), False),
    'picodrive': ('PicoDrive', ('gamegear', 'mastersystem', 'megacd', 'megadrive', 'sega32x'), ('.srm',), True),
    'pokemini': ('PokeMini', ('pokemini',), ('.eep',), True),
    'potator': ('Potator', ('supervision',), None, True),
    'ppsspp': ('PPSSPP', ('psp',), None, True),
    'prosystem': ('ProSystem', ('atari7800',), (), True),
    'puae': ('PUAE', ('amiga1200', 'amiga4000', 'amiga500', 'amigacd32', 'amigacdtv'), None, True),
    'px68k': ('PX68K', ('x68000',), None, False),
    'quasi88': ('QUASI88', ('pc88',), None, True),
    'race': ('RACE', ('ngp', 'ngpc'), ('.ngf',), True),
    'same_cdi': ('SAME_CDI', ('cdi',), None, False),
}


def core_artifact_names(core, system, member, kind, slot='quicksave', options=None):
    """Exact per-content candidates; never infer ownership from a shared root.

    Documentation evidence and unresolved layouts are recorded in the CORE
    status files. A candidate is not proof that a title has a native save.
    """
    if core not in CORE_LAYOUTS:
        raise NotImplementedError(f'Unresearched core: {core}')
    _, systems, suffixes, states = CORE_LAYOUTS[core]
    if system not in systems:
        raise ValueError(f'{core} is not listed for manifest system {system}')
    member = portable_member(member)
    if member.suffix.lower() in ('.zip', '.7z'):
        raise NotImplementedError('Archive launch member identity is unresolved')
    stem = member.stem
    options = options or {}
    if kind == 'state':
        if not states:
            raise NotImplementedError(f'{core}: savestate support is not established for the installed version')
        if slot == 'quicksave':
            suffix = '.state'
        elif slot == 'auto':
            suffix = '.state.auto'
        elif isinstance(slot, str) and re.fullmatch(r'slot[1-9][0-9]*', slot):
            suffix = '.state' + slot[4:]
        else:
            raise ValueError(f'Invalid RetroArch state slot: {slot}')
        return (stem + suffix, stem + suffix + '.png')
    if kind != 'save':
        raise ValueError(f'Invalid artifact kind: {kind}')
    if core == 'nestopia' and system == 'fds':
        formats = {'sav_ups': ('.sav', '.ups'), 'ups': ('.ups',), 'ips': ('.ips',)}
        mode = options.get('nestopia_fds_savefile_format')
        if mode not in formats:
            raise NotImplementedError('Read the effective Nestopia FDS savefile format; do not guess')
        suffixes = formats[mode]
    elif core == 'opera':
        if options.get('opera_nvram_storage') != 'per game':
            raise NotImplementedError('Shared or unresolved Opera NVRAM requires a format-aware adapter')
    elif core == 'puae' and system in ('amigacd32', 'amigacdtv'):
        suffixes = ('.nvr',)
    elif ((core == 'mesen' and system == 'fds')
          or (core == 'mupen64plus_next' and system == 'n64dd')
          or (core == 'picodrive' and system == 'megacd')):
        raise NotImplementedError(f'{core}/{system}: disk save layout is not established')
    if suffixes is None:
        raise NotImplementedError(f'{core}/{system}: shared storage or unverified save layout; no whole-file fallback')
    if not suffixes:
        raise NotImplementedError(f'{core}: no frontend battery save documented; disk/container writes remain unverified')
    return tuple(stem + suffix for suffix in suffixes)


def core_artifact_paths(profile, identity, system, content_path, config_file,
                        *, working_dir, application_dir=None, session=None, options=None):
    """Resolve selected-installation artifacts using actual generated config.

    The caller supplies F2/F3's exact member/version identity and launch config.
    No RetroBat defaults are synthesized from the shipped template: its empty
    state directory and generated launcher settings are not effective roots.
    """
    profile.require_connected()
    if profile.frontend != 'retrobat' or identity.installation_id != profile.id:
        raise ValueError('Artifact does not belong to the selected RetroBat installation')
    if identity.runtime != 'retroarch':
        raise ValueError('Core artifacts require a RetroArch runtime identity')
    content = Path(content_path)
    if not all(Path(path).is_absolute() for path in (content, config_file, working_dir)):
        raise ValueError('Core artifacts require absolute content, config and launch working directory')
    expected = Path(profile.roms).joinpath(*portable_member(identity.member).parts)
    if (content.resolve() != expected.resolve()
            or not expected.resolve().is_relative_to(Path(profile.roms).resolve())):
        raise ValueError('Resolved launch content does not match the exact RomM member')
    names = core_artifact_names(identity.core, system, identity.member,
                                identity.kind, identity.slot, options)
    library = CORE_LAYOUTS[identity.core][0]
    roots = effective_directories(config_file, content, library, {},
                                  application_dir, session, working_dir=working_dir)
    key = 'saves' if identity.kind == 'save' else 'states'
    if key not in roots:
        raise NotImplementedError(f'Effective RetroArch {key} directory is unknown')
    return tuple(roots[key] / name for name in names)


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
    home = Path.home()
    cwd = Path(working_dir) if working_dir is not None else Path.cwd()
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
