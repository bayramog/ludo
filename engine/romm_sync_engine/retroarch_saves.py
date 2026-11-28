"""Read-only RetroArch directory resolution and recoverable artifact writes."""

import os
import re
import shutil
import tempfile
from pathlib import Path
from .save_adapters import portable_member, require_idle
from .save_channels import state_suffix


# Source revisions and limitations: docs/windows/core-b3-evidence.md.
# These are opt-in filename contracts, not installation/runtime capabilities.
CORE_FILE_LAYOUTS = {
    'hatari': (('atarist',), (), True),
    'hatarib': (('atarist',), (), True),
    'holani': (('lynx',), (), True),
    'jollycv': (('colecovision', 'crvision'), ('srm',), True),
    'kronos': (('saturn', 'segastv'), (), True),
    'm2000': (('p2000t',), (), True),
    'mame': (tuple("""
        adam advision apfm1000 apple2 apple2gs aquarius arcadia archimedes
        astrocade atom bbcmicro camplynx casloopy cave cdi coco crvision
        electron fm7 fmtowns gaelco gamate gamecom gamepock gmaster gp32 gw
        hbmame lcdgames mame megaduck model2 neogeo64 odyssey2 oricatmos
        pegasus pv1000 scv segastv supracan ti99 tutor tvgames vc4000 vg5k
        vsmile xegs zinc
        """.split()), (), None),
    'mame2000': (('mame',), (), None),
    'mame2003_midway': (('mame',), (), None),
    'mame2010': (('mame', 'segastv'), (), False),
    'mame2014': (('gaelco', 'mame', 'segastv'), (), None),
    'mednafen_gba': (('gba',), ('sav-md5', 'eep-md5', 'srm'), True),
    'mednafen_lynx': (('lynx',), (), True),
    'mednafen_ngp': (('ngp', 'ngpc'), ('flash',), True),
    'mednafen_pce': (('pcengine', 'pcenginecd'), ('srm',), True),
    'mednafen_pce_fast': (('pcengine', 'pcenginecd'), ('srm',), True),
    'mednafen_pcfx': (('pcfx',), ('srm',), True),
    'mednafen_psx_hw': (('psx',), (), True),
    'mednafen_saturn': (('saturn',), (), True),
    'mednafen_snes': (('snes',), ('srm', 'rtc'), True),
    'mednafen_supergrafx': (('supergrafx',), ('srm',), True),
    'mednafen_vb': (('virtualboy',), ('srm',), True),
    'mednafen_wswan': (('wswan', 'wswanc'), ('srm',), True),
    'melonds': (('nds',), ('sav',), True),
    'melondsds': (('nds',), ('srm',), True),
}

_SAVE_FILENAMES = {
    'srm': '{stem}.srm', 'rtc': '{stem}.rtc', 'flash': '{stem}.flash',
    'sav': '{stem}.sav', 'sav-md5': '{stem}.{md5}.sav',
    'eep-md5': '{stem}.{md5}.eep',
}

_SAVE_MODE_OPTIONS = {
    'mednafen_gba': ('gba_use_mednafen_save_method', {
        'mednafen': ('sav-md5', 'eep-md5'), 'libretro': ('srm',),
    }),
}


def core_artifact_paths(core, system, content_path, config_file, library_name,
                        kind, defaults, *, save_format=None, slot=None,
                        rom_md5=None, application_dir=None, session=None,
                        core_options=None):
    """Resolve only documented per-content files using the existing RA layers.

    Callers supply the actual loaded member, runtime library name, generated
    config and session settings. No RetroBat template/installation root is
    silently substituted. Paths are not proof of native format compatibility;
    restore still needs SaveIdentity, exclusive ownership and a version policy.
    """
    if core not in CORE_FILE_LAYOUTS:
        raise NotImplementedError(f'Unresearched core file layout: {core}')
    systems, formats, states = CORE_FILE_LAYOUTS[core]
    if system not in systems:
        raise ValueError(f'{core} is not a pinned manifest variant for {system}')
    if (not isinstance(library_name, str) or not library_name
            or len(portable_member(library_name).parts) != 1):
        raise ValueError('Actual runtime library name must be one portable component')
    content = Path(content_path)
    if not content.is_absolute():
        raise ValueError('Exact loaded content path must be absolute')
    portable_member(content.name)
    if kind == 'save':
        if save_format not in formats:
            raise NotImplementedError(
                f'{core}/{system}: save layout unknown or shared/container storage; '
                'requires a format-aware adapter, never a whole-file fallback')
        if core in _SAVE_MODE_OPTIONS:
            option, modes = _SAVE_MODE_OPTIONS[core]
            mode = (core_options or {}).get(option)
            if mode not in modes:
                raise NotImplementedError(f'{core}: effective {option} is unknown')
            if save_format not in modes[mode]:
                raise ValueError(f'{core}: save format does not match effective {option}')
        if save_format.endswith('-md5') and (
                not isinstance(rom_md5, str)
                or not re.fullmatch(r'[0-9a-f]{32}', rom_md5)):
            raise ValueError('Core-computed ROM MD5 is required; archive hashes are not substitutes')
        filename = _SAVE_FILENAMES[save_format].format(stem=content.stem, md5=rom_md5)
        root_key = 'saves'
    elif kind == 'state':
        if states is not True:
            reason = ('source metadata declares no serialization' if states is False
                      else 'driver/version-specific serialization remains unknown')
            raise NotImplementedError(f'{core}/{system}: {reason}')
        suffix = state_suffix(slot)
        if suffix is None:
            raise ValueError('State slot must be a numbered bank slot or auto')
        filename = content.stem + suffix
        root_key = 'states'
    else:
        raise ValueError('Artifact kind must be save or state')
    portable_member(filename)
    directories = effective_directories(
        config_file, content, library_name, defaults, application_dir, session)
    if root_key not in directories:
        raise NotImplementedError(f'{core}/{system}: effective {root_key} directory is unknown')
    path = directories[root_key] / filename
    return ({'payload': path, 'thumbnail': path.with_name(path.name + '.png')}
            if kind == 'state' else {'payload': path})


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
                          application_dir=None, session=None):
    """Resolve base -> core -> content-directory -> game -> session settings.

    Non-directory roots are refused rather than redirected to an unrelated
    installation. Directory creation belongs to the restore caller.
    """
    config_file, content = Path(config_file), Path(content_path)
    values = read_config(config_file)
    home, cwd = Path.home(), Path.cwd()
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
