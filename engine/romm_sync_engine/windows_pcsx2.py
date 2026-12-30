"""Windows PCSX2 paths. Resolve the same installation for the picker and launch."""
from functools import lru_cache
import hashlib
import os
from pathlib import Path
import re
import shutil
import tempfile
import time

from . import (emulator_build, folder_saves, pcsx2_standalone as pcsx2, ps2_memcard, switch_emulators,
               windows_emulators, windows_retrobat)


@lru_cache(maxsize=64)
def _option(path, stamp, option):
    # Qt's QStringLiteral can leave only the UTF-16 spelling in a Windows
    # executable. Never launch a discovered binary, even to get its version.
    return any(emulator_build._file_holds(path, option.encode(enc))
               for enc in ('ascii', 'utf-16le'))


def has_option(executable, option):
    try:
        path = Path(executable)
        st = path.stat()
        return _option(path, (st.st_dev, st.st_ino, st.st_mtime_ns, st.st_size), option)
    except OSError:
        return False


def data_root(executable, key, settings=None, *, override=None):
    """Return (data directory, argv). Portable has priority over -datapath."""
    folder = Path(executable).parent
    marker = folder / 'portable.txt'
    portable = marker.is_file() or (folder / 'portable.ini').is_file()
    name = 'PCSX2' if key == 'pcsx2' else 'ARMSX2'
    if portable:
        sub = marker.read_text(encoding='utf-8-sig').strip() if marker.is_file() else ''
        # EmuFolders appends the contents of portable.txt to AppRoot.
        if Path(sub).anchor:
            raise ValueError('Use a relative folder in portable.txt.')
        root = folder / sub
    else:
        root = windows_emulators._documents() / name
    custom = override if override is not None else switch_emulators.setting(f'{key}_data_dir', settings)
    if not custom or Path(custom) == root:
        return root, []
    if portable:
        raise ValueError('Reset the data folder. This portable build selects its own folder.')
    selected = Path(custom)
    if (not selected.is_absolute() or not selected.is_dir()
            or selected.name.casefold() != name.casefold() or not has_option(executable, '-datapath')):
        raise ValueError(f'Select an existing {name} folder with a build supporting -datapath.')
    # PCSX2 itself adds the last component.
    return selected, ['-datapath', str(selected.parent)]


def configuration(executable, key, settings):
    data, args = data_root(executable, key, settings)
    ini = data / 'inis' / 'PCSX2.ini'
    try:
        text = ini.read_text(encoding='utf-8-sig')
    except FileNotFoundError:
        text = ''
    folders = pcsx2.folders(data, text=text)
    if any(not p.is_absolute() or not Path(p.anchor).is_dir() for p in folders.values()):
        raise ValueError('A configured PCSX2 drive is unavailable.')
    return ini, folders, args, text


def status(row, settings):
    key, exe = row['key'], row['executable']
    row['data_directory'] = str(windows_emulators.data_dir(key, '', settings))
    if not exe:
        row['path_error'] = bool(row['custom_path'])
        return
    row['gamecfg'] = pcsx2.supports_gamecfg(exe)
    try:
        ini, folders, _, _ = configuration(exe, key, settings)
        row.update(data_directory=str(ini.parent.parent), settings_file=str(ini),
                   memory_card_directory=str(folders['MemoryCards']),
                   bios_directory=str(folders['Bios']), state_directory=str(folders['Savestates']))
    except (OSError, ValueError):
        row['path_error'] = True


def _slot_paths(memory, text):
    for section, key, value, _ in pcsx2._ini_lines(text):
        if section == 'memorycards' and key and key.endswith('_filename') and value:
            yield (memory / value).resolve()


def check_card(card, memory=None, text=''):
    """Refuse common/shared names, links and slots owned by the user's INI."""
    card = Path(card)
    if (not card.is_absolute() or not Path(card.anchor).is_dir()
            or card.suffix.lower() != '.ps2' or re.fullmatch(r'Mcd\d+', card.stem, re.I)
            or card.is_symlink() or (card.exists() and
                                     (not card.is_file() or card.stat().st_nlink > 1))):
        raise ValueError(f'Not a private PS2 game card: {card.name}')
    if memory and card.resolve() in _slot_paths(memory, text):
        raise ValueError('This PS2 card is assigned to a PCSX2 slot.')
    return card


def retrobat_dirs(ra):
    """Additional flat scan/watch roots. Never substitute the last console on error."""
    try:
        layout = windows_retrobat.ps2(ra)
    except (OSError, ValueError):
        return {}
    if layout is None:
        return None
    return {'saves': layout.cards, 'states': layout.states}


def retrobat_system(ra, rom):
    layout = windows_retrobat.ps2(ra)
    if layout:
        return layout.system_dir(rom)
    return getattr(getattr(ra, 'bios_manager', None), 'system_dir', None)


def assigned_slots(ra):
    """Read each standalone configuration once per scan."""
    settings = getattr(ra, 'settings', None)
    slots = set()
    for key, spec in pcsx2.specs().items():
        exe = windows_emulators.executable(key, spec, settings)
        if exe:
            _, folders, _, text = configuration(exe, key, settings)
            slots.update(_slot_paths(folders['MemoryCards'], text))
    return slots


def managed_card(ra, card):
    """Check active standalone slots for core launches and restores too."""
    layout = windows_retrobat.ps2(ra)
    if layout and card.parent.resolve() != layout.cards.resolve():
        raise ValueError('The RetroBat PS2 save directory changed.')
    check_card(card)
    if card.resolve() in assigned_slots(ra):
        raise ValueError('This PS2 card is assigned to a PCSX2 slot.')
    return card


def slot_path(card, memory):
    """PCSX2 appends the slot name to MemoryCards, even for absolute paths."""
    memory = memory.resolve()
    card = card.resolve()
    try:
        return os.path.relpath(card, memory)
    except ValueError:
        if memory.drive == card.drive or card.drive.startswith('\\\\'):
            raise
    return junction_slot(card, memory)


def junction_slot(card, memory):
    # NTFS directory junctions span local volumes and survive atomic card
    # replacement. Do not replace an existing directory or ask for elevation.
    from _winapi import CreateJunction
    memory.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(str(card.parent).encode()).hexdigest()[:16]
    link = memory / ('.ludo-' + digest)
    if not os.path.lexists(link):
        CreateJunction(str(card.parent), str(link))
    if not link.samefile(card.parent):
        raise ValueError('The PCSX2 card junction points to a different save folder.')
    return str(Path(link.name) / card.name)


def create_card(card, image):
    card.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=card.parent) as tmp:
        staged = Path(tmp) / card.name
        staged.write_bytes(image)
        # Windows rename refuses to overwrite a card created meanwhile.
        staged.rename(card)


def link_pcee2(card, link):
    # Never remove an existing slot or fall back to a shared card.
    if os.path.lexists(link):
        if not link.is_symlink() or link.resolve() != card.resolve():
            raise ValueError('PCEE2 already has a different card for this game.')
        if card.exists():
            return
    if not card.exists():
        create_card(card, ps2_memcard.format_card())
    if not os.path.lexists(link):
        try:
            link.symlink_to(card)
        except OSError as exc:
            raise ValueError('PCEE2 requires permission to create a symbolic link on Windows. '
                             'Use LRPS2 or standalone PCSX2 instead.') from exc
    if not link.is_symlink() or link.resolve() != card.resolve():
        raise ValueError('The PCEE2 memory card link changed.')


def check_idle(settings):
    if any(windows_emulators.pids(key, settings) for key in ('retroarch', *pcsx2.specs())):
        raise ValueError('RetroArch or a PS2 emulator is already running.')


def launcher(ra, rom, executable, platform_name, slug, key, regions=None):
    """Prepare only a private per-game card. Preserve global PCSX2 settings."""
    from .sync_core import cache_dir, library_dir, title_ids
    check_idle(ra.settings)
    exe = windows_emulators.validate_executable(executable)
    if not pcsx2.supports_gamecfg(exe):
        raise ValueError('This build needs -gamecfg support to use the synced PS2 card.')
    _, folders, args, text = configuration(exe, key, ra.settings)
    rom = content(rom)
    disc = pcsx2.disc_to_boot(rom)
    if not disc.is_file() or disc.suffix.lower() in ('.m3u', '.cue'):
        raise ValueError('The PS2 disc image is unavailable.')
    layout = windows_retrobat.ps2(ra, executable=exe)
    if layout:
        card = layout.cards / (rom.stem + '.ps2')
    else:
        core = (ra._ps2_core_for_card(rom, platform_name, slug)
                if ra.get_save_subdir_mode('saves') == 'core' else None)
        card = ra._pcee2_card_home(rom, core)
        if not card:
            raise ValueError('Choose a PS2 save folder.')
    memory = folders['MemoryCards']
    check_card(card, memory, text)
    if layout:
        managed_card(ra, card)
    bios = folders['Bios']
    if not pcsx2.has_bios(bios):
        region = ra._ps2_disc_region(disc, regions)
        preferred = ra._pick_ps2_bios(region, rom) if region else ''
        images = ra._ps2_bios_images(rom)
        pcsx2.provide_bios(bios, [p for p in images if not preferred or p.name == preferred])
        if not pcsx2.has_bios(bios):
            raise ValueError('No usable PS2 BIOS. Check the PCSX2 BIOS folder.')

    earlier = None if layout else library_dir() / 'saves' / rom.parent.name / card.name
    if card.exists():
        private_image(card)
    elif earlier and earlier.is_file():
        private_image(check_card(earlier, memory, text))
    card.parent.mkdir(parents=True, exist_ok=True)
    slot = slot_path(card, memory)
    if not card.exists():
        image = (earlier.read_bytes() if earlier and earlier.is_file()
                 else ps2_memcard.format_card())
        create_card(card, image)
    try:
        serial = title_ids.title_id_from_rom(disc, platform='ps2')
    except Exception:
        serial = ''
    own = pcsx2.user_game_settings(folders['GameSettings'], serial)
    cfg = cache_dir() / 'pcsx2' / (rom.stem + '.ini')
    pcsx2.write_game_config(cfg, card, memory, base_settings=own, slot_path=slot)
    return [str(exe), *args, *pcsx2.command(exe, disc, cfg)[1:]]


def content(rom):
    """Keep the playlist's stem for every disc, including folder installs."""
    path = Path(rom)
    if not path.is_dir():
        return path
    files = [f for f in path.iterdir() if f.is_file()]
    for extensions in (('.m3u',), ('.cue',), ('.iso', '.bin', '.chd', '.cso', '.gz', '.zso', '.mdf')):
        matches = [f for f in files if f.suffix.lower() in extensions]
        if len(matches) == 1:
            return matches[0]
        if matches:
            raise ValueError('Choose a PS2 disc or playlist from this folder.')
    raise ValueError('No PS2 disc found in this folder.')


def option_files(ra, rom, names):
    if windows_retrobat.ps2(ra):
        from .sync_core import cache_dir
        # RetroBat deletes/rebuilds its own core overrides before launching.
        return [cache_dir() / 'retrobat' / name / (Path(rom).stem + '.opt') for name in names]
    cfg = ra.find_retroarch_config_dir() or ra._unconfigured_tree()
    if not cfg:
        return []
    if ra.get_retroarch_config_setting('game_specific_options', 'true') == 'false':
        raise ValueError('Enable game-specific core options in RetroArch to use a private PS2 card.')
    from . import windows_retroarch
    raw = ra.get_retroarch_config_setting('rgui_config_directory', '') or ''
    directory = windows_retroarch.resolve(raw, Path(cfg), ra.retroarch_executable) or Path(cfg) / 'config'
    return [Path(directory) / name / (Path(rom).stem + '.opt') for name in names]


def core_ready(ra, rom, key):
    """A failed option write must never silently switch to a shared card."""
    check_idle(ra.settings)
    card = ra._pcee2_card_home(rom, key)
    if not card:
        raise ValueError('Choose a RetroArch PS2 save folder.')
    managed_card(ra, card)
    if card.is_file():
        private_image(card)
    if key == 'pcee2':
        system = retrobat_system(ra, rom)
        if not system:
            raise ValueError('Choose a RetroArch system directory for PCEE2.')
        link = Path(system) / 'pcsx2' / 'memcards' / card.name
        if os.path.lexists(link) and (not link.is_symlink() or link.resolve() != card.resolve()):
            raise ValueError('PCEE2 already has a different card for this game.')
    return card


def verify_options(ra, rom, key, card):
    from .sync_core import PS2_CORE_FOLDERS
    paths = [p for p in ra._ps2_option_files(rom) if p.parent.name in PS2_CORE_FOLDERS[key]]
    expected = ({ra.PCEE2_SLOT1_KEY: card.name, ra.PCEE2_SLOT2_ENABLE_KEY: 'disabled'}
                if key == 'pcee2' else {ra.PCSX2_SHARED_CARDS_KEY: 'disabled'})
    if not paths:
        raise ValueError('Cannot find the RetroArch core options folder.')
    for path in paths:
        raw = ra._cfg_raw_lines(path, expected)
        if any(ra._cfg_line_value(raw.get(k)) != v for k, v in expected.items()):
            raise ValueError('Unable to set a private PS2 card in RetroArch.')


def snapshot(card):
    """Include the volume and file ID, not just the drive letter."""
    check_card(card)
    path = card
    while True:
        try:
            st = path.stat()
            return (path, st.st_dev, st.st_ino,
                    (st.st_mtime_ns, st.st_size) if path == card else None)
        except FileNotFoundError:
            if path.parent == path:
                raise
            path = path.parent


def private_image(path):
    card = ps2_memcard.Card.open(path)
    serial = ps2_memcard.card_save_id(card)
    if not serial and ps2_memcard.save_contents(card.image()):
        raise ValueError('Refusing to use a shared or unidentified PS2 card.')
    return serial


def replace_card(manager, target, populate, suffix='.backup', *, expected=None):
    """Prepare and validate in the destination volume, then replace once."""
    managed_card(manager.retroarch, target)
    if manager._ps2_card_in_use():
        raise ValueError('The PS2 card is in use.')
    before = snapshot(target)
    if expected is not None and before != expected:
        raise ValueError('The PS2 card changed before staging.')
    if before[0] not in (target, target.parent):
        target.parent.mkdir(parents=True, exist_ok=True)
        before = snapshot(target)
        if before[0] != target.parent:
            raise ValueError('The PS2 card appeared before staging.')
    with tempfile.TemporaryDirectory(prefix='.ludo-', dir=target.parent) as temp:
        staged = Path(temp) / target.name
        # Keep the prior backup intact until Windows accepts the card swap.
        # A locked backup must not discard the last local copy on cleanup.
        backup = None
        try:
            original = None
            if before[0] == target:
                original = private_image(target)
                with tempfile.NamedTemporaryFile(dir=target.parent, prefix='.ludo-',
                                                 suffix=suffix, delete=False) as f:
                    backup = Path(f.name)
                shutil.copyfile(target, backup)
                shutil.copyfile(backup, staged)
            populate(staged)
            incoming = private_image(staged)
            if original and (not incoming or not ps2_memcard.folder_matches(incoming, original)):
                raise ValueError('This memory card belongs to another game.')
            managed_card(manager.retroarch, target)
            if manager._ps2_card_in_use() or snapshot(target) != before:
                raise ValueError('The PS2 card changed or is now in use.')
            os.replace(staged, target)
        except Exception:
            if backup is not None:
                backup.unlink(missing_ok=True)
            raise
        if backup is not None:
            try:
                dest = target.with_name(target.name + suffix)
                if suffix == '.local':
                    dest = folder_saves.backup_path(target.parent, target.name + '.local')
                elif suffix == '.backup' and dest.is_file() and time.time() - dest.stat().st_mtime < 1:
                    # Windows can refuse the swap. Keep the rolling backup intact until it succeeds.
                    shutil.copyfile(dest, folder_saves.backup_path(target.parent, target.name + '.local'))
                os.replace(backup, dest)
            except OSError as exc:
                manager.log(f'PS2 card restored. Local backup kept at {backup}: {exc}')


def restore(manager, op, target, device_id, session_id, *, whole):
    """RomM only learns of a restore once the private card is in place."""
    from .sync_core import cache_dir, RomMClient
    before = snapshot(target)
    parent = cache_dir() / 'incoming_saves'
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as temp:
        incoming = Path(temp) / ('save.ps2' if whole else 'save.zip')
        if not manager._stage_save(op, incoming, None, session_id):
            return None
        digest = RomMClient.compute_content_hash(incoming)
        current = manager._ps2_card_path(op, (manager.retroarch.save_dirs or {}).get('saves'))
        if current != target or manager._ps2_card_in_use() or snapshot(target) != before:
            raise ValueError('The PS2 card changed during download.')
        if whole:
            replace_card(manager, target, lambda staged: shutil.copyfile(incoming, staged),
                         expected=before)
        else:
            data = incoming.read_bytes()
            ids = ps2_memcard.zip_save_ids(data)
            if len(ids) != 1:
                raise ValueError('Expected a single PS2 game save.')
            serial = ids.pop()
            replace_card(manager, target,
                         lambda staged: ps2_memcard.restore_zip(str(staged), data, serial),
                         expected=before)
        if device_id:
            manager.romm_client.confirm_save_downloaded(
                op.get('save_id'), 'saves', device_id, content_hash=digest)
        return digest
