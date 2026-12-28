"""Windows RPCS3 paths as used by File.cpp, vfs_config.cpp and persistent_settings.

Never rewrite the emulator's settings. A selected USB installation, RetroBat
drive or player that cannot be verified is not a reason to pick another.
"""
import configparser
import io
import shutil
import tempfile
import time
import zipfile
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import stat

from . import (folder_saves, profiles, ps3_games, rpcs3_common, sigil_saves,
               switch_emulators, windows_retrobat)


@dataclass(frozen=True)
class Installation:
    exe: Path
    root: Path
    drive: Path
    flash: Path
    user: str


def _text(path):
    try:
        return path.read_text(encoding='utf-8-sig')
    except FileNotFoundError:
        if path.is_symlink():
            raise
        return ''


def _directory(path):
    if (not path.is_absolute() or not path.parent.is_dir() or path.is_symlink() and not path.exists()
            or path.exists() and not path.is_dir()):
        raise ValueError(f'RPCS3 directory unavailable: {path}')
    return path.resolve()


def root_dir(exe, settings=None):
    # On Windows RPCS3 strips the final component (including an empty one)
    # of RPCS3_CONFIG_DIR, just as it does for GetModuleFileName.
    beside = Path(exe).parent
    portable = beside / 'portable'
    override = os.environ.get('RPCS3_CONFIG_DIR', '')
    root = portable if portable.is_dir() else beside
    if root == beside and override:
        root = Path(override) if override.endswith(('/', '\\')) else Path(override).parent
    if not root.is_absolute() or not root.is_dir() or not Path(exe).is_file():
        raise ValueError('The selected RPCS3 installation is unavailable.')
    root = root.resolve()
    custom = switch_emulators.setting('rpcs3_data_dir', settings)
    if custom and Path(custom).expanduser().resolve() not in (root, root / 'config'):
        raise ValueError('The selected RPCS3 folder does not match the running configuration.')
    return root


def _value(raw):
    """The scalar forms RPCS3 and RetroBat emit. Never guess a broken path."""
    raw = raw.strip()
    if raw.startswith('"'):
        value, end = json.JSONDecoder().raw_decode(raw)
        tail = raw[end:]
    elif raw.startswith("'"):
        match = re.fullmatch(r"'((?:[^']|'')*)'(.*)", raw)
        if not match:
            raise ValueError('Unterminated RPCS3 path.')
        value, tail = match[1].replace("''", "'"), match[2]
    else:
        value, tail = re.split(r'(?:^|\s+)#', raw, maxsplit=1)[0].rstrip(), ''
    if tail.strip() and not tail.lstrip().startswith('#'):
        raise ValueError('Invalid RPCS3 path.')
    if any(ord(c) < 32 or c in '<>"|?*' for c in value):
        raise ValueError('Invalid RPCS3 path.')
    return value


def _vfs(root):
    keys = ('$(EmulatorDir)', '/dev_hdd0/', '/dev_flash/')
    entries = {}
    for line in _text(root / 'config' / 'vfs.yml').splitlines():
        if not line.strip() or line.lstrip().startswith('#') or line in ('---', '...'):
            continue
        key, colon, raw = line.partition(':')
        name = key.strip().strip('"\'')
        if name not in keys:
            if not colon or any(k in key for k in keys) or line.startswith(('{', '[', '<<')):
                raise ValueError('Cannot read RPCS3 vfs.yml.')
            continue
        if (not colon or name in entries or key[:1].isspace()
                or key.strip() not in (name, f'"{name}"', f"'{name}'")):
            raise ValueError('Ambiguous RPCS3 vfs.yml.')
        entries[name] = _value(raw)
    token = keys[0]
    base = entries.get(token) or str(root)

    def drive(name):
        value = entries.get(f'/{name}/') or token + name + '/'
        path = value.replace(token, base.rstrip('/\\') + '/')
        if '$(' in path:
            raise ValueError('Unresolved RPCS3 path.')
        return _directory(Path(path))

    return drive('dev_hdd0'), drive('dev_flash')


def checked(root, *parts):
    """Reject junctions, symlinks and shared files below a resolved drive."""
    path = root
    for part in parts:
        path = path / part
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        if (stat.S_ISLNK(info.st_mode)
                or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or (not stat.S_ISDIR(info.st_mode) and
                    (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1))):
            raise ValueError(f'Unsafe RPCS3 path: {path}')
    return path


def _player(root, drive, settings):
    player = switch_emulators.setting('rpcs3_user', settings)
    if not player:
        if profiles.profiles_in_use():
            raise ValueError('Choose an RPCS3 user for this Ludo profile in [Emulators] rpcs3_user.')
        ini = configparser.RawConfigParser()
        try:
            ini.read_string(_text(root / 'GuiConfigs' / 'persistent_settings.dat'))
        except configparser.Error as exc:
            raise ValueError('Cannot read the active RPCS3 user.') from exc
        player = ini.get('Users', 'active_user', fallback='').strip('"')
    home = checked(drive, 'home')
    if not player:
        existing = [p.name for p in home.iterdir() if re.fullmatch('[0-9]{8}', p.name)] if home.is_dir() else []
        if existing and existing != [ps3_games.USER]:
            raise ValueError('Select the active player in RPCS3 first.')
        player = ps3_games.USER
    if not re.fullmatch('[0-9]{8}', player) or not int(player):
        raise ValueError('Invalid RPCS3 user.')
    folder = checked(home, player)
    if not folder.is_dir() and (player != ps3_games.USER or
                                (home.is_dir() and any(home.iterdir()))):
        raise ValueError('Selected RPCS3 user is missing.')
    return player


def installation(exe, settings=None):
    root = root_dir(exe, settings)
    drive, flash = _vfs(root)
    expected = windows_retrobat.storage('rpcs3', exe)
    if expected and drive != expected.resolve():
        raise ValueError('RPCS3 drive differs from RetroBat. Start the game in RetroBat first.')
    if drive == flash:
        raise ValueError('RPCS3 firmware and games cannot share one folder.')
    return Installation(Path(exe), root, drive, flash, _player(root, drive, settings))


def launch(exe, rom, bios, settings, env):
    from . import windows_emulators
    inst = installation(exe, settings)
    target = ps3_games.game_root(rom)
    if not target or not target.exists():
        raise ValueError('The PS3 game is unavailable.')
    if target.is_dir():
        game = target / 'PS3_GAME' if (target / 'PS3_GAME').is_dir() else target
        if not (game / 'USRDIR' / 'EBOOT.BIN').is_file():
            raise ValueError('Missing PS3 USRDIR/EBOOT.BIN.')
        if game == target and game.parent.name.casefold() == 'game':
            title = ps3_games.read_sfo(game / 'PARAM.SFO').get('TITLE_ID', '')
            if title.upper() != game.name.upper() or game.resolve().parent != inst.drive / 'game':
                raise ValueError('The installed PS3 game does not match the selected drive or title.')
    elif target.suffix.lower() not in ('.iso', '.bin', '.elf', '.self'):
        raise ValueError('Select a PS3 disc image or an installed game.')
    if not rpcs3_common.firmware_installed(inst.flash):
        if windows_emulators.pids('rpcs3', settings):
            raise ValueError('Close RPCS3 before installing the PS3 firmware.')
        error = rpcs3_common.install_firmware(
            inst.flash, bios, lambda folder, args: [str(exe), *args], env=env)
        if error:
            return None, error
        if inst != installation(exe, settings):
            raise ValueError('The selected RPCS3 installation changed.')
    from . import rpcs3_standalone
    return rpcs3_standalone.command(exe, target, user=inst.user), None


def target(ra):
    """Only the emulator that will play the game. No Windows drive links."""
    status = ra.standalone_emulator_status('PlayStation 3', 'ps3')
    if status.get('optional'):
        if not status['installed']:
            raise ValueError('The selected RPCS3 build is unavailable or conflicting.')
        return installation(status['executable'], ra.settings)
    system = getattr(ra.bios_manager, 'system_dir', None)
    if not system or ps3_games.CORE not in (ra.get_available_cores() or {}):
        raise ValueError('No active PS3 drive.')
    drive = ps3_games.core_drive(system)
    if not Path(system).is_dir() or not drive.is_absolute():
        raise ValueError('The PS3 system directory is unavailable.')
    return Installation(Path(ra.retroarch_executable), drive.parent, drive.resolve(),
                        drive.parent / 'dev_flash', ps3_games.USER)


def local_game(local):
    """Identify installed games even if the library entry still points to a PKG."""
    from . import ps3_packages
    if not local or not Path(local).exists():
        return None
    path = Path(local)
    # Avoid walking the entire installation on every sync or recheck.
    if path.is_dir() and ((path / 'PS3_GAME/PARAM.SFO').is_file()
                          or (path / 'PARAM.SFO').is_file() and (path / 'USRDIR').is_dir()):
        root = path
    else:
        root = ps3_games.game_root(path)
    if not root:
        return None
    if root.suffix.lower() == '.pkg':
        try:
            package = ps3_packages.read_package(root)
        except (OSError, ps3_packages.PackageError):
            return None
        title = package.title_id if package.kind == 'game' else ''
    elif root.is_dir():
        sfo = root / 'PS3_GAME' / 'PARAM.SFO' if (root / 'PS3_GAME').is_dir() else root / 'PARAM.SFO'
        title = ps3_games.read_sfo(sfo).get('TITLE_ID', '').upper()
        if sfo.parent == root and root.parent.name.casefold() == 'game' and root.name.upper() != title:
            return None
    else:
        from . import title_ids
        title = (title_ids.title_id_from_rom(root, platform='ps3') or '').upper()
    if not re.fullmatch(r'[A-Z]{4}[0-9]{5}', title):
        return None
    return sigil_saves.Game(platform='ps3', title_id=title, save_id=title), root


def versions(folder):
    for child in sorted(folder.iterdir()):
        checked(folder, child.name)
        if child.is_dir():
            yield from versions(child)
        else:
            yield child, windows_retrobat.identity(child)


@dataclass(frozen=True)
class Save:
    inst: Installation
    game: sigil_saves.Game
    disc: Path
    data: Path
    volume: tuple
    versions: tuple

    def folders(self, serial):
        return [path for path, _ in self.versions if path.name.upper().startswith(serial)]


def snapshot(manager, rom_id):
    """Re-read the selected player, mount, game and local progress after network I/O."""
    ra = manager.retroarch
    if ra.ps3_running():
        raise ValueError('Close RPCS3 and RetroArch before syncing.')
    inst = target(ra)
    found = manager._disc_game(rom_id, 'ps3')
    if not found:
        raise ValueError('Cannot identify the PS3 game.')
    game, disc = found
    if disc.is_dir() and disc.parent.name.casefold() == 'game' and not (disc / 'PS3_GAME').is_dir():
        if disc.resolve() != inst.drive / 'game' / game.title_id:
            raise ValueError('The installed title belongs to a different PS3 drive.')
    if disc.suffix.lower() == '.pkg':
        installed = checked(inst.drive, 'game', game.title_id, 'PARAM.SFO')
        if not checked(inst.drive, 'game', game.title_id, 'USRDIR', 'EBOOT.BIN').is_file():
            raise ValueError('The PS3 package has not been installed.')
        if ps3_games.read_sfo(installed).get('TITLE_ID', '').upper() != game.title_id:
            raise ValueError('The installed PS3 title does not match the package.')
        disc = installed.parent
    data = checked(inst.drive, 'home', inst.user, 'savedata')
    volume = inst.drive.stat()
    contents = []
    if data.is_dir():
        for folder in sorted(data.iterdir()):
            # Other B/N serials are different discs or store titles, never
            # an alternate save ID. Do not traverse their save files.
            name = folder.name.upper()
            if not name.startswith(game.title_id) and not re.match('[AC-MO-Z][A-Z]{3}[0-9]{5}', name):
                continue
            if checked(data, folder.name).is_dir():
                contents.append((folder, tuple(versions(folder))))
    return Save(inst, game, disc, data, (volume.st_dev, volume.st_ino), tuple(contents))


def _mirror(base, user):
    # Sigil wants dev_hdd0 literally. A private tree also isolates restores
    # from the live folders until every check has passed. No symlink privilege.
    return base / 'dev_hdd0' / 'home' / user / 'savedata'


def collect(save, serial):
    folders = save.folders(serial)
    if not folders:
        return None
    game = sigil_saves.Game(platform='ps3', title_id=serial, save_id=serial)
    with tempfile.TemporaryDirectory() as tmp:
        for folder in folders:
            shutil.copytree(folder, _mirror(Path(tmp), save.inst.user) / folder.name)
        result = sigil_saves.collect(game, ps3_games.LAYOUT, str(save.disc), tmp,
                                     game_ids=[serial], profile=save.inst.user)
    if not result.data:
        raise ValueError('Cannot back up the existing PS3 save.')
    return result.data, folder_saves.unit_newest(folders)


def _validate(data, serial):
    names = set()
    with zipfile.ZipFile(io.BytesIO(data)) as unit:
        for item in unit.infolist():
            name = item.filename.rstrip('/')
            parts = name.split('/')
            if (not serial or not parts[0].upper().startswith(serial)
                    or (not item.is_dir() and len(parts) < 2)
                    or any(not part or part.endswith((' ', '.')) for part in parts)
                    or any(c in name for c in '\\:<>|?*"') or name.casefold() in names
                    or stat.S_ISLNK(item.external_attr >> 16)):
                raise ValueError('The archive does not belong to this PS3 game.')
            names.add(name.casefold())
    if not names:
        raise ValueError('Empty PS3 save.')


def restore(manager, rom_id, data, backups, before):
    if not before or snapshot(manager, rom_id) != before:
        raise ValueError('The PS3 game, profile or local save changed during download.')
    serial = manager._ps3_save_id(rom_id, ps3_games.saves_in(data))
    _validate(data, serial)
    user = before.inst.user
    game = sigil_saves.Game(platform='ps3', title_id=serial, save_id=serial)
    here = collect(before, serial)
    if here:
        out = Path(backups) / 'ps3' / user / f'{serial}-{time.time_ns()}.zip'
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(here[0])
    with tempfile.TemporaryDirectory(dir=before.inst.drive) as tmp:
        _mirror(Path(tmp), user).mkdir(parents=True)
        sigil_saves.restore(data, game, ps3_games.LAYOUT, str(before.disc), tmp,
                            game_ids=[serial], profile=user, overwrite_local=True)
        ready = sorted(_mirror(Path(tmp), user).iterdir())
        if not ready or any(not p.is_dir() or not p.name.upper().startswith(serial) for p in ready):
            raise ValueError('RPCS3 produced no matching save.')
        if snapshot(manager, rom_id) != before:
            raise ValueError('The active PS3 save changed before restore.')
        before.data.mkdir(parents=True, exist_ok=True)
        undo = []
        try:
            for folder in ready:
                dest = checked(before.data, folder.name)
                if dest.exists():
                    old = Path(tmp) / dest.name
                    dest.rename(old)
                    undo.append((old, dest))
                folder.rename(dest)
                undo.append((dest, folder))
        except (OSError, ValueError):
            for src, dest in reversed(undo):
                src.rename(dest)
            raise
    return f'the PS3 save for {before.game.title_id}'


def units(manager, games):
    result = []
    for game in games:
        rid = game.get('rom_id')
        try:
            save = snapshot(manager, rid)
            if not save.versions:
                continue
            saves = {p.name: ps3_games.read_sfo(p / 'PARAM.SFO') for p in save.folders('')}
            serial = manager._ps3_save_id(rid, saves)
            got = collect(save, serial) if serial else None
            if not got or snapshot(manager, rid) != save:
                continue
        except (OSError, ValueError, sigil_saves.SigilError) as exc:
            manager.log(f'Save-sync: PS3 save deferred: {exc}')
            continue

        def pack(dest, data=got[0]):
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            return dest
        result.append(('ps3', rid, save.game.title_id.lower(), pack, float(got[1])))
    return result
