"""Windows Vita3K launch and saves, bound to one configuration and user."""
from dataclasses import dataclass
import io
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import stat
import subprocess
import tempfile
import time
import zipfile

from . import (profiles, ps3_games, retrodeck_vita3k as vita, sigil_saves,
               switch_emulators, vita_games, windows_emulators as win,
               windows_retrobat as bat)
from .windows_emulators import checked
from .windows_retrobat import identity
from .windows_rpcs3 import _value, versions


SPEC = {'name': 'Vita3K', 'platforms': vita._PLATFORMS, 'covers': vita.covers,
        'binaries': ('Vita3K',), 'folder': 'vita3k'}


def status(ra, rom=None):
    pins = {ra.get_core_override(slug) for slug in vita_games.SLUGS} - {''}
    if len(pins) > 1:
        raise ValueError('Conflicting PS Vita core choices.')
    if pins and 'standalone:vita3k' not in pins:
        return {}
    custom = switch_emulators.setting('vita3k_path', ra.settings)
    root = bat.retroarch_root(ra)
    if root and not custom:
        choice = bat._option(bat.paths(root).home, 'psvita', rom, 'emulator')
        if choice == 'libretro' and not pins:
            return {}
        exe = next((str(p) for base in ('emulators', 'system/emulators')
                    for p in [root / base / 'vita3k' / 'Vita3K.exe']
                    if p.is_file() and not p.is_symlink()), '')
    else:
        if not pins and not custom and ra.retroarch_executable and (
                vita_games.CORE in (ra.get_available_cores() or {})):
            return {}
        exe = win.executable('vita3k', SPEC, ra.settings)
    if not exe and not (pins or custom or root):
        return {}
    return {'key': 'vita3k', 'name': 'Vita3K', 'optional': True,
            'installed': bool(exe), 'executable': exe}


def _path(path):
    if not path.is_absolute() or '..' in path.parts:
        raise ValueError('Vita3K needs an absolute local path.')
    return checked(Path(path.anchor), *path.parts[1:])


def _settings(path):
    """Only the two top-level YAML scalars emitted by Vita3K are relevant."""
    if not path.is_file() or path.stat().st_size > 2**20:
        raise ValueError('Open Vita3K once to initialize config.yml.')
    result = {}
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        if not line or line[0].isspace() or line.startswith(('#', '---', '...')):
            continue
        key, sep, value = line.partition(':')
        if key.strip() not in ('pref-path', 'user-id'):
            continue
        if not sep or key.strip() in result or value.strip().startswith(('[', '{', '!', '&', '*', '>', '|')):
            raise ValueError('Ambiguous Vita3K configuration.')
        try:
            result[key.strip()] = _value(value)
        except ValueError as exc:
            raise ValueError('Invalid Vita3K configuration value.') from exc
    if 'pref-path' not in result:
        raise ValueError('Cannot read the Vita3K data path or user.')
    return result


def _user(root, chosen):
    users = checked(root, 'ux0', 'user')
    found = []
    for p in users.iterdir() if users.is_dir() else ():
        if not re.fullmatch('[0-9]{2,}', p.name):
            continue
        xml = checked(users, p.name, 'user.xml')
        if not xml.is_file():
            continue
        user = bat._xml(xml)
        if user.tag != 'user' or user.get('id', p.name) != p.name:
            raise ValueError('Vita3K user ID differs from its folder.')
        found.append(p.name)
    if chosen:
        if chosen not in found:
            raise ValueError('Select an existing Vita3K user.')
        return chosen
    if len(found) > 1:
        raise ValueError('Select a Vita3K user before syncing.')
    return found[0] if found else ''


@dataclass(frozen=True)
class Installation:
    exe: Path
    config: Path
    root: Path
    user: str


def installation(exe, settings=None, rom=None):
    exe = _path(win.validate_executable(exe))
    portable = checked(exe.parent, 'portable')
    folder = portable if portable.is_dir() else exe.parent
    cfg = checked(folder, 'config.yml')
    values = _settings(cfg)
    pref = values.get('pref-path', '')
    if folder == portable:
        root = checked(portable, 'fs')
    elif pref:
        # RetroBat also generates .\..\..\saves\psvita\vita3k\. Vita3K
        # resolves it in the launch working directory, beside Vita3K.exe.
        path = Path(pref.replace('\\', '/'))
        if not path.is_absolute() and (PureWindowsPath(pref).anchor or ':' in pref):
            raise ValueError('Ambiguous Vita3K pref-path.')
        root = _path(Path(os.path.normpath(exe.parent / path)))
    else:
        roaming = win._folder('APPDATA', Path.home() / 'AppData/Roaming')
        root = _path(roaming / 'Vita3K/Vita3K')
    selected = switch_emulators.setting('vita3k_data_dir', settings)
    if not root.is_dir() or (selected and win.validate_directory(selected) != root):
        raise ValueError('Check the Vita3K data folder and pref-path.')
    if bat.installation(exe) and bat.storage('vita3k', exe, rom) != root:
        raise ValueError('Vita3K data differs from RetroBat. Start this game in RetroBat first.')
    user = _user(root, values.get('user-id'))
    expected = switch_emulators.setting('vita3k_user', settings)
    if (expected and expected != user) or (not expected and profiles.profiles_in_use()):
        raise ValueError('Match [Emulators] vita3k_user to the current Vita3K user for this profile.')
    return Installation(exe, cfg, root, user)


_RESERVED = re.compile(r'CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]', re.I)


def _members(archive):
    seen = set()
    for item in archive.infolist():
        name = item.filename.rstrip('/')
        parts = name.split('/')
        if (item.orig_filename != item.filename
                or any(not p or p.endswith((' ', '.')) or _RESERVED.fullmatch(p.split('.')[0])
                for p in parts) or any(c in name for c in '\\:<>|?*"')
                or name.casefold() in seen or stat.S_ISLNK(item.external_attr >> 16)
                or item.flag_bits & 1):
            raise ValueError('Unsafe Vita archive member.')
        seen.add(name.casefold())
        if not item.is_dir():
            yield name, item


def _metadata(raw):
    info = ps3_games.parse_sfo(raw)
    title = info.get('TITLE_ID', '')
    slot = info.get('INSTALL_DIR_SAVEDATA') or title
    if (not re.fullmatch('[A-Z0-9]{9}', title) or info.get('CATEGORY') != 'gd'
            or not re.fullmatch('[A-Za-z0-9_-]{1,31}', slot) or _RESERVED.fullmatch(slot)):
        raise ValueError('Select a base PS Vita game with valid sce_sys/param.sfo.')
    return sigil_saves.Game(platform='psvita', title_id=title, save_id=slot, raw_serial=title)


def game_source(rom, inst=None):
    path = Path(rom) if rom else None
    if path and path.is_file() and path.suffix.lower() in ('.m3u', '.psvita'):
        # RetroBat launchers are references. Only trust the installed SFO.
        marker = _path(path.absolute())
        ids = re.findall(r'\[([A-Za-z0-9]{9})\]', marker.stem)
        if marker.suffix.lower() == '.m3u':
            if marker.stat().st_size > 65536:
                raise ValueError('Invalid Vita playlist.')
            entries = [s.strip() for s in marker.read_text(encoding='utf-8-sig').splitlines()
                       if s.strip() and not s.lstrip().startswith('#')]
            ids = entries or ids
        if not inst or len(ids) != 1 or not re.fullmatch('[A-Za-z0-9]{9}', ids[0]):
            raise ValueError('Select a reference to one installed Vita title.')
        title = ids[0].upper()
        app = checked(inst.root, 'ux0', 'app', title)
        if not checked(app, 'eboot.bin').is_file():
            raise ValueError('Install the game in Vita3K before opening its RetroBat reference.')
        source, game = game_source(app)
        if game.title_id != title:
            raise ValueError('The installed Vita title differs from the reference.')
        return source, game
    source = vita_games.game_source(rom) if rom else None
    if not source or not source.exists():
        raise ValueError('No PS Vita game found.')
    source = _path(source.absolute())
    if source.is_dir():
        if not checked(source, 'eboot.bin').is_file():
            raise ValueError('Missing Vita eboot.bin.')
        meta = checked(source, 'sce_sys', 'param.sfo')
        if meta.stat().st_size > 262144:
            raise ValueError('Invalid Vita metadata.')
        return source, _metadata(meta.read_bytes())
    if source.suffix.lower() == '.pkg':
        raise ValueError(vita.PKG_MESSAGE)
    if source.suffix.lower() not in ('.zip', '.vpk'):
        raise ValueError('Choose a Vita .vpk, .zip or extracted game.')
    try:
        with zipfile.ZipFile(source) as archive:
            files = dict(_members(archive))
            metadata = [name for name in files if name.lower().endswith('sce_sys/param.sfo')
                        and 'savedata' not in name.lower().split('/')[:-2]]
            if len(metadata) != 1 or files[metadata[0]].file_size > 262144:
                raise ValueError('Select an archive containing one Vita game.')
            name = metadata[0]
            if name[:-len('sce_sys/param.sfo')] + 'eboot.bin' not in files:
                raise ValueError('Missing eboot.bin in Vita archive.')
            return source, _metadata(archive.read(name))
    except (zipfile.BadZipFile, NotImplementedError) as exc:
        raise ValueError('Unreadable Vita game archive.') from exc


def _installed(inst, game):
    app = checked(inst.root, 'ux0', 'app', game.title_id)
    if not app.exists():
        return False
    if (not checked(app, 'eboot.bin').is_file()
            or game_source(app)[1] != game):
        raise ValueError('Incomplete or mismatched Vita3K installation. Check the installed title.')
    return True


def launch(exe, rom, settings, bios):
    inst = installation(exe, settings, rom)
    source, game = game_source(rom, inst)
    if win.pids('vita3k', settings):
        raise ValueError('Close Vita3K before starting another game.')
    installed = _installed(inst, game)
    if not installed and vita._size(source) > shutil.disk_usage(inst.root).free:
        raise ValueError('Not enough space to install this PS Vita game.')
    args = [str(inst.exe), '-w', '-f', '-c', str(inst.config)]
    bat_root = bat.installation(inst.exe)
    if bat_root:
        bios = bat.paths(bat_root).bios
    if not vita._has(checked(inst.root, 'vs0')) or not vita._has(checked(inst.root, 'sa0')):
        # The same PUP name can refer to the main firmware or the font set.
        # Follow the RetroDECK size rule and exclude unrelated preinstall packages.
        wanted = vita._firmware_to_install(inst.root, bios)
        allowed = {*vita.FIRMWARE, 'PSP2UPDAT_FONT.PUP', 'FONT_FRESH.PUP'}
        packages = [p for p in wanted or () if p.name.upper() in allowed]
        if not vita._has(inst.root / 'vs0') and not any(
                p.stat().st_size > vita._MAIN_SIZE for p in packages):
            raise ValueError('Install PS Vita firmware in Vita3K or supply PSVUPDAT.PUP.')
        for path in packages:
            result = subprocess.run([*args, '--firmware', str(_path(path))],
                                    cwd=inst.exe.parent, stdin=subprocess.DEVNULL, check=False)
            if result.returncode or installation(exe, settings, rom) != inst:
                raise ValueError('Vita3K firmware installation failed or its data folder changed.')
        if not vita._has(checked(inst.root, 'vs0')):
            raise ValueError('Vita3K did not install the PS Vita firmware.')
    # Vita3K installs and auto-boots positional content. Never reinstall an existing app.
    return [*args, '-F', *(['-r', game.title_id] if installed else [str(source)])]


@dataclass(frozen=True)
class Save:
    inst: Installation
    source: Path
    game: sigil_saves.Game
    folder: Path
    state: tuple


def snapshot(manager, rom_id):
    """A core uses Ludo's established layout. An unavailable standalone never falls back."""
    if manager.is_retroarch_running() or win.pids('vita3k', manager.settings):
        raise ValueError('Close Vita3K and RetroArch before syncing.')
    rom = (manager._game_for_rom(rom_id) or {}).get('local_path')
    choice = status(manager.retroarch, rom)
    if not choice:
        return None
    inst = installation(choice['executable'], manager.settings, rom)
    if not inst.user:
        raise ValueError('Initialize a Vita3K user first.')
    source, game = game_source(rom, inst)
    _installed(inst, game)  # Refuse conflicting installations, allow pre-launch sync.
    account = checked(inst.root, 'ux0', 'user', inst.user)
    folder = checked(account, 'savedata', game.save_id)
    volume = inst.root.stat()
    state = (volume.st_dev, volume.st_ino, identity(inst.exe), identity(inst.config),
             identity(account / 'user.xml'), identity(source / 'sce_sys/param.sfo'
                                                      if source.is_dir() else source),
             identity(folder), tuple(versions(folder)) if folder.exists() else ())
    return Save(inst, source, game, folder, state)


def _mirror(save, root):
    user = save.inst.user
    profile = Path(root) / 'ux0/user' / user
    profile.mkdir(parents=True)
    shutil.copyfile(save.inst.root / 'ux0/user' / user / 'user.xml', profile / 'user.xml')
    return profile / 'savedata' / save.game.save_id


def _collect(save):
    if not save.state[-1]:
        return None
    with tempfile.TemporaryDirectory() as temp:
        shutil.copytree(save.folder, _mirror(save, temp))
        result = sigil_saves.collect(save.game, vita_games.LAYOUT, str(save.source), temp,
                                     game_ids=[save.game.save_id], profile=save.inst.user)
    if not result.data:
        raise ValueError('Cannot back up existing Vita save.')
    _validate(result.data, save.game.save_id)
    return result.data


def unit(manager, rom_id, save):
    data = _collect(save)
    if not data:
        return None

    def pack(dest):
        if snapshot(manager, rom_id) != save:
            raise ValueError('Vita3K user or progress changed before upload.')
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return dest
    return ('psvita', rom_id, save.game.title_id.lower(), pack, [save.folder])


def _validate(data, slot):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        files = list(_members(z))
        if not files or any(not path.startswith(slot + '/') for path, _ in files):
            raise ValueError('This is not a save for the selected Vita game.')


def restore(manager, rom_id, data, backups, save):
    game, user = save.game, save.inst.user
    _validate(data, game.save_id)
    local = _collect(save)
    if local:
        dest = Path(backups) / 'psvita' / user / f'{game.title_id}-{time.time_ns()}.zip'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(local)
    with tempfile.TemporaryDirectory(dir=save.inst.root) as tmp:
        ready = _mirror(save, tmp)
        ready.parent.mkdir()
        sigil_saves.restore(data, game, vita_games.LAYOUT, str(save.source), tmp,
                            game_ids=[game.save_id], profile=user, overwrite_local=True)
        if (not checked(ready.parent, ready.name).is_dir()
                or not any(versions(ready)) or list(ready.parent.iterdir()) != [ready]):
            raise ValueError('Vita3K produced no matching save.')
        if snapshot(manager, rom_id) != save:
            raise ValueError('Vita3K data, profile, or local save changed.')
        folder = save.folder
        folder.parent.mkdir(parents=True, exist_ok=True)
        old = None
        if folder.exists():
            # Keep the original outside the staging tree even if rollback fails.
            old = folder.with_name(f'.ludo-{game.title_id}-{time.time_ns()}')
            folder.rename(old)
        try:
            ready.rename(folder)
        except OSError:
            if old:
                old.rename(folder)
            raise
        if old:
            shutil.rmtree(old)
    return f'the Vita save for {game.title_id}'
