"""Select a Windows shadPS4 build and bind one PS4 save to its active player."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import stat
import zipfile

from . import (profiles, shadps4, switch_emulators, windows_emulators as win,
               windows_retrobat as bat)
from .windows_emulators import checked
from .windows_retrobat import identity
from .windows_rpcs3 import versions


def _local(path):
    path = Path(path)
    if not path.is_absolute() or '..' in path.parts or path.drive.startswith('\\'):
        raise ValueError('Choose an absolute local shadPS4 path.')
    return checked(Path(path.anchor), *path.parts[1:])


def _json(path, default):
    if not path.exists():
        return default
    value = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(value, type(default)):
        raise ValueError(f'Invalid shadPS4 settings in {path.name}.')
    return value


def working_directory(exe):
    # QtLauncher keeps builds in launcher/versions/... but writes user/ at
    # its own root. Start the backend there and watch the game process.
    folder = Path(exe).parent
    for parent in folder.parents:
        if parent.name.casefold() == 'launcher' and (
                parent.parent / 'shadPS4QtLauncher.exe').is_file():
            return parent.parent
    return folder


def _backend(path, version=None):
    path = _local(win.validate_executable(path))
    if path.name.lower() != 'shadps4qtlauncher.exe':
        return path
    root = path.parent
    catalog = checked(root, 'launcher', 'versions.json')
    builds = _json(catalog, [])
    builds = [row for row in builds if isinstance(row, dict)]
    if version == 'default':
        # Qt's default may point outside the catalog. Only honor a known build.
        import configparser
        ini = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            ini.read(checked(root, 'launcher', 'qt_ui.ini'), encoding='utf-8-sig')
            selected = ini.get('version_manager', 'versionSelected', fallback='')
        except configparser.Error as exc:
            raise ValueError('Cannot read the selected shadPS4 version.') from exc
        target = Path(selected.replace('\\\\', '/').replace('\\', '/'))
        builds = [row for row in builds if isinstance(row.get('path'), str) and
                  root / row['path'].replace('\\', '/') == root / target]
    elif version and version.lower() == 'pre-release':
        builds = sorted((row for row in builds if row.get('type') == 1),
                        key=lambda x: str(x.get('date', '')), reverse=True)[:1]
    elif version or bat.installation(path):
        def release(row):
            match = re.fullmatch(r'v\.?(\d+\.\d+\.\d+)', str(row.get('name')), re.I)
            return match[1] if match else ''
        if version:
            builds = [row for row in builds if version in (release(row), row.get('name'))]
        elif len(builds) > 1:
            stable = [row for row in builds if row.get('type') == 0 and release(row)]
            builds = sorted(stable, key=lambda r: tuple(map(int, release(r).split('.'))),
                            reverse=True)[:1]
    if len(builds) != 1:
        raise ValueError('Select the installed shadPS4.exe build in Ludo.')
    entry = builds[0]
    if not isinstance(entry, dict) or not isinstance(entry.get('path'), str):
        raise ValueError('Invalid shadPS4 version entry.')
    target = _local(root / entry['path'].replace('\\', '/'))
    if (not target.is_relative_to(root) or target.name.lower() != 'shadps4.exe'
            or working_directory(target) != root or not target.is_file()):
        raise ValueError('The selected shadPS4 build is unavailable.')
    return target


def status(ra, rom=None):
    from .sync_core import STANDALONE_EMULATORS
    settings = ra.settings
    pins = {ra.get_core_override(s) for s in shadps4.SLUGS} - {'', None}
    if len(pins) > 1 or pins - {shadps4.CORE, 'standalone:shadps4'}:
        raise ValueError('Conflicting PS4 emulator choices.')
    root = bat.retroarch_root(ra)
    custom = switch_emulators.setting('shadps4_path', settings)
    version, choice = None, None
    if root and not custom:
        home = bat.paths(root).home
        choice = bat._option(home, 'ps4', rom, 'emulator')
        version = bat._option(home, 'ps4', rom, 'shadps4_version')
        if choice not in (None, '', 'auto', 'libretro', 'shadps4'):
            raise ValueError('Unsupported RetroBat PS4 emulator.')
        if choice == 'libretro' and bat._option(home, 'ps4', rom, 'core') not in (
                None, '', 'auto', shadps4.CORE) and not pins:
            raise ValueError('Unsupported RetroBat PS4 core.')
    if shadps4.CORE in pins or (not pins and choice == 'libretro'):
        return {}
    if root and not custom:
        exe = next((p for folder in ('emulators', 'system/emulators')
                    for name in ('shadPS4QtLauncher.exe', 'shadPS4.exe')
                    for p in [root / folder / 'shadps4' / name] if p.is_file()), '')
    else:
        exe = win.executable(shadps4.KEY, STANDALONE_EMULATORS[shadps4.KEY], settings)
    if not (exe or root or custom or pins) and ra.ps4_on_core(exe):
        return {}
    return {'key': shadps4.KEY, 'name': 'shadPS4', 'installed': bool(exe),
            'executable': str(_backend(exe, version)) if exe else ''}


@dataclass(frozen=True)
class Installation:
    root: Path
    home: Path
    user: str
    exe: Path
    core: bool

    @property
    def saves(self):
        return checked(self.home, self.user, 'savedata')


def installation(exe, settings=None, *, system=None):
    exe = _local(win.validate_executable(exe))
    core = system is not None
    if core:
        root = _local(shadps4.core_data_dir(system))
        cwd = exe.parent
    else:
        exe = _backend(exe)
        cwd = working_directory(exe)
        portable = checked(cwd, 'user')
        root = portable if portable.is_dir() else _local(
            win._folder('APPDATA', Path.home() / 'AppData/Roaming') / 'shadPS4')
        pinned = switch_emulators.setting('shadps4_data_dir', settings)
        if pinned and _local(pinned) != root:
            raise ValueError('The configured shadPS4 data directory is not active.')
    config = checked(root, 'config.json')
    if not config.exists() and checked(root, 'config.toml').exists():
        raise ValueError('Open this shadPS4 build to migrate its legacy settings before syncing.')
    general = _json(config, {}).get('General', {})
    if not isinstance(general, dict) or not isinstance(general.get('home_dir', ''), str):
        raise ValueError('Invalid shadPS4 home_dir.')
    custom = general.get('home_dir', '')
    if custom:
        raw = Path(custom.replace('\\', '/'))
        if (raw.anchor and not raw.is_absolute()) or (core and not raw.is_absolute()):
            raise ValueError('Ambiguous shadPS4 home_dir.')
        home = _local(os.path.abspath(cwd / raw))
        if not home.is_dir():
            raise ValueError('The selected shadPS4 home is offline.')
    else:
        home = checked(root, 'home')
    if not core:
        expected = bat.storage(shadps4.KEY, cwd / 'shadPS4.exe')
        if expected and (root != cwd / 'user' or home != expected):
            raise ValueError('Open the game in RetroBat to refresh the shadPS4 save path.')
    users = checked(root, 'users.json')
    user = '1000'
    if users.exists():
        group = _json(users, {}).get('Users')
        rows = group.get('user') if isinstance(group, dict) else None
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise ValueError('Invalid shadPS4 user list.')
        ids = [r.get('user_id') for r in rows if type(r.get('player_index')) is int
               and r['player_index'] == 1]
        if len(ids) != 1 or type(ids[0]) is not int or not 0 < ids[0] <= 2147483647:
            raise ValueError('Select exactly one player 1 in shadPS4.')
        user = str(ids[0])
    expected = switch_emulators.setting('shadps4_user', settings)
    if (expected and expected != user) or (not expected and profiles.profiles_in_use()):
        raise ValueError('Match this Ludo profile to player 1 with shadps4_user.')
    if not checked(home, user).exists() and shadps4._has_old_data(root):
        raise ValueError(shadps4.OLD_SAVES)
    return Installation(root, home, user, exe, core)


def content(rom):
    if not rom:
        raise ValueError('No local PS4 game.')
    path = _local(rom)
    if path.suffix.lower() == '.m3u':
        items = [x.strip() for x in path.read_text(encoding='utf-8-sig').splitlines()
                 if x.strip() and not x.lstrip().startswith('#')]
        if len(items) != 1:
            raise ValueError('Choose one PS4 game.')
        path = _local(path.parent / items[0].replace('\\', '/'))
    game = shadps4.resolve_rom(path)
    if not game or not _local(game).is_file():
        raise ValueError('PS4 game is unavailable.')
    if game.suffix.lower() == '.pkg':
        raise ValueError(str(shadps4.PKG_MESSAGE))
    if game.name.lower() != 'eboot.bin' and game.suffix.lower() != '.zar':
        raise ValueError('Choose an eboot.bin or a .zar game.')
    return game


def _ready(inst, game, staging=False):
    title = shadps4.save_id(game)
    if not title or not re.fullmatch('[A-Z]{4}[0-9]{5}', title):
        raise ValueError('Cannot identify the PS4 game from param.sfo.')
    if inst.core and game.suffix.lower() == '.zar':
        raise ValueError(str(shadps4.ZAR_MESSAGE))
    folder = checked(inst.saves, title)
    for pending in (shadps4._aside(folder), shadps4._part(folder)):
        if _local(pending).exists() and not (staging and pending == shadps4._part(folder)):
            raise ValueError('Review the interrupted PS4 restore before playing or syncing.')
    return title, folder


def _core(ra):
    system = getattr(getattr(ra, 'bios_manager', None), 'system_dir', None)
    if not system or shadps4.CORE not in (ra.get_available_cores() or {}):
        raise ValueError('Choose a RetroArch system directory and install the shadPS4 core.')
    return installation(ra.retroarch_executable, ra.settings, system=system)


def launch(ra, game, exe=None):
    if win.pids(shadps4.KEY, ra.settings) or win.pids('retroarch', ra.settings):
        raise ValueError('Close shadPS4 and RetroArch first.')
    inst = installation(exe, ra.settings) if exe else _core(ra)
    _ready(inst, game)
    for name in ('savedata', 'inputs', 'trophy'):
        checked(inst.home, inst.user, name).mkdir(parents=True, exist_ok=True)
    if exe:
        return [str(inst.exe), '--fullscreen', 'true', '-g', str(game)]


@dataclass(frozen=True)
class Save:
    inst: Installation
    game: Path
    title: str
    folder: Path
    state: tuple


def snapshot(manager, rom_id, staging=False):
    ra = manager.retroarch
    if manager.is_retroarch_running() or win.pids(shadps4.KEY, ra.settings):
        raise ValueError('Close shadPS4 and RetroArch before syncing.')
    rom = (manager._game_for_rom(rom_id) or {}).get('local_path')
    choice = status(ra, rom)
    if choice and not choice['installed']:
        raise ValueError('The selected shadPS4 build is unavailable.')
    inst = installation(choice['executable'], ra.settings) if choice else _core(ra)
    game = content(rom)
    title, folder = _ready(inst, game, staging)
    files = tuple(versions(folder)) if folder.exists() else ()
    state = (identity(inst.exe), identity(inst.root / 'config.json'),
             identity(inst.root / 'users.json'), identity(game), identity(folder), files)
    return Save(inst, game, title, folder, state)


def _unchanged(manager, rom_id, before, staging=False):
    if before != snapshot(manager, rom_id, staging):
        raise ValueError('The PS4 build, game, player or progress changed.')


def units(manager, games):
    for game in games:
        rid = game.get('rom_id')
        try:
            before = snapshot(manager, rid)
            if not shadps4.has_save(before.folder):
                continue
            if shadps4.half_written(before.folder):
                manager.log('PS4 save unfinished. Sync deferred until the game closes cleanly.')
                continue
            when = shadps4.newest(before.folder)
        except (OSError, ValueError) as exc:
            manager.log(f'PS4 save unavailable: {exc}')
            continue

        def pack(dest, save=before, rom_id=rid):
            _unchanged(manager, rom_id, save)
            result = shadps4.pack(save.folder, save.title, dest)
            _unchanged(manager, rom_id, save)
            return result
        yield 'ps4', rid, before.title, pack, when


_DEVICE = re.compile(r'(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|COM[0-9¹²³]|LPT[0-9¹²³])', re.I)


def _validate(staged):
    seen, names = set(), {}
    with zipfile.ZipFile(staged) as z:
        for item in z.infolist():
            name = item.filename.removesuffix('/')
            parts = name.split('/')
            if (item.orig_filename != item.filename or stat.S_ISLNK(item.external_attr >> 16)
                    or item.flag_bits & 1 or name.casefold() in seen
                    or any(not p or p.endswith(('.', ' ')) or _DEVICE.fullmatch(p.split('.')[0].rstrip())
                           or re.search(r'[\\:<>|?*"\x00-\x1f]', p) for p in parts)
                    or [p.lower() for p in parts[-2:]] == ['sce_sys', 'corrupted']):
                raise ValueError('Unsafe or incomplete PS4 archive.')
            seen.add(name.casefold())
            for i in range(1, len(parts) + 1):
                key = '/'.join(parts[:i])
                if names.setdefault(key.casefold(), key) != key:
                    raise ValueError('Ambiguous Windows save path.')


def restore(manager, rom_id, staged, backups, before):
    _validate(staged)
    _unchanged(manager, rom_id, before)
    if shadps4.half_written(before.folder):
        raise ValueError('Finish the local PS4 save before restoring.')
    count = shadps4.restore(staged, before.folder, before.title,
                            Path(backups) / 'ps4' / before.inst.user,
                            guard=lambda: _unchanged(manager, rom_id, before, staging=True))
    return f'{count} PS4 save(s) for {before.title}'
