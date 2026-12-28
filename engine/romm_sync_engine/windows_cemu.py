"""Resolve the same Windows Cemu installation for launch, backup and restore.

Standalone Cemu (CemuApp::OnInit, ActiveSettings) owns settings.xml.
-m changes only the MLC. The libretro port gets a separate drive and
account from RetroArch and never uses this XML file.
"""
from pathlib import Path
import shutil
import tempfile

from . import cemu_saves, switch_emulators, windows_emulators


def mlc_identity(mlc):
    """Identify the directory behind a drive letter, even before first boot."""
    folder = Path(mlc)
    while True:
        try:
            info = folder.stat()
            return folder, info.st_dev, info.st_ino
        except FileNotFoundError:
            # The default MLC may not exist yet. Pin its closest existing
            # parent instead, but never treat a missing drive as a new MLC.
            if folder.parent == folder:
                raise
            folder = folder.parent


def restore_parts(archive, parts, destinations, backup, before_replace):
    """Stage a full pack on the save volume before replacing any live part."""
    from . import folder_saves

    title = destinations['meta'].parent
    title.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='.ludo-', dir=title))
    undo = []
    rollback_error = None
    try:
        for part, prefix in parts.items():
            folder_saves._replace_with_root(archive, prefix, work / part, None)

        # The cache may be on a different drive. Finish all copies before
        # swapping directories and keep same-second retries separate.
        if backup and any(destinations[p].exists() for p in parts):
            backup.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=backup.parent) as tmp:
                pending = Path(tmp) / 'parts'
                for part in parts:
                    dest = destinations[part]
                    if dest.exists():
                        shutil.copytree(dest, pending / part / dest.name)
                pending.rename(backup.with_name(backup.name + work.name))

        # A game can start or the player can change during a slow backup.
        if before_replace:
            before_replace()
        for part in sorted(parts):
            dest = destinations[part]
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                old = work / ('old-' + part)
                dest.rename(old)
                undo.append((old, dest))
            (work / part).rename(dest)
            undo.append((dest, work / part))
    except BaseException:
        for src, dst in reversed(undo):
            try:
                src.rename(dst)
            except OSError as exc:
                # Try the other parts too, but keep any original we could
                # not put back (for example, if Cemu still has it open).
                rollback_error = exc
        if rollback_error:
            raise OSError(f'Wii U save rollback failed; kept files in {work}') from rollback_error
        raise
    finally:
        if not rollback_error:
            shutil.rmtree(work, ignore_errors=True)


def _settings(path):
    # Only the Windows desktop needs the XML parser. Decky omits ElementTree.
    import xml.etree.ElementTree as ET

    try:
        root = ET.parse(path).getroot()
    except FileNotFoundError:
        return '', None
    except (ET.ParseError, OSError, LookupError, UnicodeError) as exc:
        raise ValueError('Cannot read settings.xml for the selected Cemu build.') from exc
    if root.tag != 'content':
        raise ValueError('Unexpected Cemu settings.xml format.')
    mlc = (root.findtext('mlc_path') or '').strip()
    raw = (root.findtext('Account/PersistentId') or '').strip()
    if raw in ('', '0'):
        return mlc, None
    if not raw.isdecimal() or not cemu_saves.MIN_ACCOUNT <= int(raw) <= 0xffffffff:
        raise ValueError('Select a valid account in Cemu.')
    return mlc, int(raw)


def install_for(executable, settings=None):
    """Resolve Cemu's own configuration before applying a Ludo MLC override."""
    if not executable or not Path(executable).is_file():
        raise ValueError('The selected Cemu executable is unavailable.')
    root = windows_emulators.data_dir('cemu', executable, settings)
    legacy = switch_emulators.setting('cemu_data_dir', settings)
    if legacy and Path(legacy) != root:
        # W3 treated this as a configuration folder. Cemu has no switch
        # for it, so never reinterpret the old value as an MLC.
        raise ValueError('Reset the old Cemu folder or select the MLC in Ludo.')
    configured, pid = _settings(root / 'settings.xml')
    override = switch_emulators.setting('cemu_mlc_dir', settings)
    if not override:
        from . import windows_retrobat
        override = windows_retrobat.storage('cemu', executable)
    mlc = None
    if override or configured:
        mlc = Path(override or configured)
        if not mlc.is_absolute():
            if override or mlc.anchor:
                raise ValueError('Choose an absolute path for the Cemu MLC.')
            # Anchor relative XML entries to this install and pass the
            # absolute result with -m so it never depends on Ludo's cwd.
            mlc = root / mlc
        if not mlc.is_dir():
            raise ValueError('The configured Cemu MLC folder is unavailable.')
    elif (root / 'mlc01').exists() and not (root / 'mlc01').is_dir():
        raise ValueError('Cemu mlc01 is not a directory.')
    return cemu_saves.Install(root, root, mlc, pid)


def account(inst, requested=None):
    """Do not fall back to a different player for a missing explicit ID."""
    listed = cemu_saves.accounts(inst.mlc)
    if requested is not None:
        if requested in listed or (requested == cemu_saves.MIN_ACCOUNT and not listed):
            return requested
        raise ValueError('The selected account is missing from this Cemu MLC.')
    if cemu_saves.MIN_ACCOUNT in listed or not listed:
        return cemu_saves.MIN_ACCOUNT
    if len(listed) == 1:
        return next(iter(listed))
    raise ValueError('Choose a Cemu account before syncing Wii U saves.')


def target(executable, settings, create=False, recheck=False):
    """One source of truth for the standalone launch and the sync worker."""
    from . import profiles
    inst = install_for(executable, settings)
    if not (create or recheck or inst.mlc.is_dir()):
        return None
    pid = profiles.cemu_account(inst, create=create)
    if isinstance(pid, dict):
        raise ValueError(pid.get('error') or 'No Cemu account for this profile.')
    if pid is None:
        pid = cemu_saves.active_account(inst)
    return inst, pid


def launch_args(executable, settings):
    inst, pid = target(executable, settings, create=True)
    args = ['-m', str(inst.mlc)] if inst.mlc_override else []
    return args + ['-a', f'{pid:08x}']


def _core_option(ra, rom):
    """RetroArch picks the first matching options file, without merging."""
    from . import windows_retroarch
    config = ra.find_retroarch_config_dir()
    if not config:
        return ''
    config = Path(config)

    def path(key, fallback):
        raw = ra.get_retroarch_config_setting(key, '') or ''
        value = windows_retroarch.resolve(raw, config, ra.retroarch_executable)
        return Path(value) if value else fallback

    folder = path('rgui_config_directory', config / 'config') / cemu_saves.CORE_DIR
    options = []
    if rom and ra.get_retroarch_config_setting('game_specific_options', 'true') != 'false':
        options.extend((folder / (rom.stem + '.opt'), folder / (rom.parent.name + '.opt')))
    if ra.get_retroarch_config_setting('global_core_options', 'false') != 'true':
        options.append(folder / 'Cemu.opt')
    options.append(path('core_options_path', config / 'retroarch-core-options.cfg'))
    for option in options:
        if option.is_file():
            lines = ra._cfg_raw_lines(option, ('cemu_account',))
            return ra._cfg_line_value(lines.get('cemu_account')) or ''
    return ''


def core_target(ra, rom, create):
    """Use the actual launch file. A folder title runs from code/*.rpx."""
    from . import windows_retrobat
    layout = windows_retrobat.for_game(ra, {'platform_slug': 'wiiu'}, cemu_saves.CORE)
    base = layout.saves if layout else (ra.save_dirs or {}).get('saves')
    if not base:
        return None
    base = Path(base)
    if not base.is_absolute() or not Path(base.anchor).is_dir():
        return None  # A new subdirectory is fine, a disconnected drive is not.
    mode = 'flat' if layout else ra.get_save_subdir_mode('saves')
    if mode == 'content':
        if not rom or not rom.parent.name:
            return None
        base /= rom.parent.name
    elif mode == 'core':
        base /= cemu_saves.CORE_DIR
    inst = cemu_saves.core_install(base)
    if not create and not inst.mlc.is_dir():
        return None
    return inst, cemu_saves.core_account(inst, _core_option(ra, rom))


def status(row, settings):
    """Enrich the build picker without writing settings or creating a user."""
    row['legacy_data_directory'] = row['custom_data_directory']
    row['custom_data_directory'] = switch_emulators.setting('cemu_mlc_dir', settings)
    if not row['executable']:
        row['path_error'] = bool(row['custom_path'])
        return
    row['settings_file'] = str(Path(row['data_directory']) / 'settings.xml')
    try:
        inst = install_for(row['executable'], settings)
        row['mlc_directory'] = str(inst.mlc)
        row['save_directory'] = str(inst.mlc / 'usr' / 'save')
    except (OSError, ValueError):
        row['path_error'] = True
