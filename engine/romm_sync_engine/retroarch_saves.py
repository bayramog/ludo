"""Read-only RetroArch directory resolution and recoverable artifact writes."""

import os
import re
import shutil
import tempfile
from pathlib import Path
from .save_adapters import require_idle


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
