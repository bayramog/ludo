"""One Windows Xenia Canary installation for launch and Xbox 360 saves.

Xenia reads the global TOML before applying its storage_root. A relative
content_root then follows that storage root. Keep the account tree, DLC and
title updates outside the save exchange.
"""
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
import re
import shutil
import tempfile
import time
import tomllib

from . import profiles, switch_emulators, windows_emulators, windows_retrobat, xenia
from .windows_emulators import checked
from .windows_retrobat import identity


@dataclass(frozen=True)
class Installation:
    executable: Path
    config: Path
    storage: Path
    content: Path
    profile: str


def _config_name(exe):
    name = exe.stem.casefold().replace('_', '-')
    if name in ('xenia-canary-mousehook', 'xenia-canary-netplay'):
        return name + '.config.toml'
    return xenia.CONFIG


def config_dir(exe, settings=None):
    custom = switch_emulators.setting('xenia_data_dir', settings)
    beside = exe.parent
    bat = windows_retrobat.installation(exe)
    if bat and not (beside / 'portable.txt').is_file():
        raise ValueError('Start Xenia in RetroBat first to initialize its portable profile.')
    if custom:
        folder = Path(custom).expanduser()
        if not folder.is_absolute() or not folder.is_dir() or (bat and folder.resolve() != beside.resolve()):
            raise ValueError('The selected Xenia configuration directory is unavailable or conflicts with RetroBat.')
        return folder
    # Recent Windows Canary builds default to portable, even without the
    # marker. Older builds can still have active settings under Documents.
    if ((beside / 'portable.txt').is_file() or (beside / _config_name(exe)).is_file()
            or (beside / 'content').is_dir()):
        return beside
    legacy = windows_emulators._documents() / 'Xenia'
    if (legacy / _config_name(exe)).is_file() or (legacy / 'content').is_dir():
        return legacy
    return beside


def _config(path):
    try:
        return tomllib.loads(path.read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        if path.is_symlink():
            raise
        return {}
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f'Invalid Xenia configuration: {path.name}') from exc


def _option(config, section, key):
    group = config.get(section, {})
    value = group.get(key, '') if isinstance(group, dict) else None
    if not isinstance(value, str) or any(ord(c) < 32 for c in value):
        raise ValueError(f'Invalid Xenia {key}.')
    return value


def _roots(config, base):
    storage = Path(_option(config, 'Storage', 'storage_root') or base)
    if not storage.is_absolute() or not storage.is_dir():
        raise ValueError('Use an existing absolute Xenia storage root.')
    value = Path(_option(config, 'Storage', 'content_root') or 'content')
    if value.anchor and not value.is_absolute():
        raise ValueError('Ambiguous Xenia content root.')
    content = storage / value
    if not content.parent.is_dir() or (content.exists() and not content.is_dir()):
        raise ValueError('The Xenia content drive is unavailable.')
    if content.is_symlink() and not content.exists():
        raise ValueError('Disconnected Xenia content directory.')
    return storage.resolve(), content.resolve()


def _account(content, xuid):
    return checked(content, xuid, 'FFFE07D1', '00010000', xuid, 'Account')


def _player(content, chosen):
    chosen = chosen.upper()
    if chosen:
        if (not xenia._XUID.fullmatch(chosen) or chosen == xenia._SHARED
                or not _account(content, chosen).is_file()):
            raise ValueError('The selected Xenia player is unavailable.')
        return chosen
    # Do not infer a player from save modification times.
    known = [p.name for p in content.iterdir()
             if xenia._XUID.fullmatch(p.name.upper()) and p.name != xenia._SHARED
             and _account(content, p.name).is_file()] if content.is_dir() else []
    if len(known) > 1:
        raise ValueError('Select a player in Xenia before syncing.')
    return known[0].upper() if known else ''


def content_dir(base):
    """Location for readers which already have the Canary config directory."""
    return _roots(_config(base / xenia.CONFIG), base)[1]


def player(base):
    config = _config(base / xenia.CONFIG)
    return _player(_roots(config, base)[1], _option(config, 'Profiles', 'logged_profile_slot_0_xuid'))


def installation(executable, settings=None, rom=None):
    exe = windows_emulators.validate_executable(executable)
    base = config_dir(exe, settings)
    path = checked(base, _config_name(exe))
    config = _config(path)
    storage, content = _roots(config, base)
    player = switch_emulators.setting('xenia_xuid', settings)
    if not player and profiles.profiles_in_use():
        raise ValueError('Set [Emulators] xenia_xuid for this Ludo profile.')
    bat = windows_retrobat.installation(exe)
    if bat:
        expected = windows_retrobat.storage('xenia', exe)
        if not expected.is_dir() or expected.resolve() != content:
            raise ValueError('Xenia content differs from RetroBat. Start this game in RetroBat first.')
        home = windows_retrobat.paths(bat).home
        hint = windows_retrobat._option(home, 'xbox360', rom, 'xenia_profile1')
        if hint:
            who = PureWindowsPath(hint).stem.upper()
            if player and player.upper() != who:
                raise ValueError('The Xenia player differs from this RetroBat game.')
            player = who
    player = player or _option(config, 'Profiles', 'logged_profile_slot_0_xuid')
    return Installation(exe, path, storage, content, _player(content, player))


def game_file(rom):
    if not rom:
        raise ValueError('Missing Xbox 360 game.')
    path = Path(rom)
    target = xenia.resolve_rom(path)
    if not target or not target.is_file():
        raise ValueError('No playable Xbox 360 game found.')
    info = xenia.package_info(target)
    if info:
        if info[0] not in xenia._GAME_PACKAGES or info[1] == '00000000':
            raise ValueError('This Xbox 360 package is not a playable game.')
    elif target.suffix.lower() not in (*xenia._IMAGES, '.xex'):
        raise ValueError('Select an Xbox 360 image, executable or game package.')
    return target.absolute()


def launch(exe, rom, settings):
    game = game_file(rom)
    inst = installation(exe, settings, game)
    args = [str(inst.executable)]
    if inst.config.is_file():
        args.append(f'--config={inst.config}')
    args += [f'--storage_root={inst.storage}', f'--content_root={inst.content}']
    if inst.profile:
        args.append(f'--logged_profile_slot_0_xuid={inst.profile}')
    return [*args, '--fullscreen=true', str(game)]


def _title(game, target):
    data = game.get('romm_data') or {}
    values = {str(value).strip().upper() for value in
              (data.get('save_target'), data.get('title_id'), xenia.title_id(target))
              if value and xenia._TITLE.fullmatch(str(value).strip())}
    if len(values) != 1 or '00000000' in values:
        raise ValueError('Missing or conflicting Xbox 360 title IDs.')
    return values.pop()


def _versions(folder):
    if not folder.exists():
        return
    if not folder.is_dir():
        raise ValueError('Expected an Xbox 360 save directory.')
    for item in sorted(folder.iterdir()):
        checked(folder, item.name)
        yield item, identity(item)
        if item.is_dir():
            yield from _versions(item)


@dataclass(frozen=True)
class Save:
    install: Installation
    title: str
    saves: Path
    headers: Path
    state: tuple


def snapshot(manager, rom_id):
    from . import sync_core
    if windows_emulators.pids('xenia', manager.settings):
        raise ValueError('Xenia is running.')
    exe = sync_core.find_standalone_executable('xenia', sync_core.STANDALONE_EMULATORS['xenia'],
                                               manager.settings)
    if not exe:
        raise ValueError('The selected Xenia build is unavailable.')
    game = manager._game_for_rom(rom_id) or {}
    target = game_file(game.get('local_path'))
    title = _title(game, target)
    inst = installation(exe, manager.settings, target)
    if not inst.profile:
        raise ValueError('Create an Xbox 360 profile in Xenia first.')
    root = checked(inst.content, inst.profile, title)
    saves = checked(root, xenia.SAVES)
    headers = checked(root, 'Headers', xenia.SAVES)
    account = _account(inst.content, inst.profile)
    state = (target, identity(target), identity(inst.executable), identity(inst.config),
             identity(account), tuple(_versions(saves)), tuple(_versions(headers)))
    return Save(inst, title, saves, headers, state)


def _header(raw, name, title):
    """Validate the original identity before converting to the short format."""
    if len(raw) == xenia._HEADER_SIZE:
        valid = (raw[4:8] == bytes.fromhex(xenia.SAVES)
                 and raw[0x140:0x144] == bytes.fromhex(title)
                 and raw[0x108:0x132].split(b'\0', 1)[0] == name.encode('utf-8')[:42])
    else:
        valid = (len(raw) >= xenia._LONG_HEADER and raw[:4] in xenia._MAGICS
                 and raw[0x344:0x348] == bytes.fromhex(xenia.SAVES)
                 and raw[0x360:0x364] == bytes.fromhex(title))
    if not valid:
        raise ValueError('Invalid Xbox 360 header or a different title or slot.')
    return xenia.short_header(raw, name, title)


def _pack(manager, rom_id, save, destination):
    if snapshot(manager, rom_id) != save:
        return None
    for slot in save.saves.iterdir():
        header = save.headers / (slot.name + '.header')
        if slot.is_dir() and header.is_file():
            _header(header.read_bytes(), slot.name, save.title)
    result = xenia.pack(save.saves, save.title, destination)
    if snapshot(manager, rom_id) != save:
        destination.unlink(missing_ok=True)
        return None
    return result


def units(manager, games):
    results = []
    for game in games:
        rid = game.get('rom_id')
        try:
            save = snapshot(manager, rid)
            if not xenia.has_save(save.saves):
                continue
            folders = [save.saves]
            if save.headers.is_dir():
                folders.append(save.headers)
            results.append(('xbox360', rid, save.title,
                            lambda d, r=rid, s=save: _pack(manager, r, s, d), folders))
        except (OSError, ValueError) as exc:
            manager.log(f'Save-sync: Xbox 360 deferred: {exc}')
    return results


def _slot_path(rel):
    parts = rel.split('/')
    if len(parts) < 2 or len(parts[0].encode('utf-8')) > 42:
        raise ValueError('Invalid Xbox 360 save slot.')
    for part in parts:
        if (not part or part.endswith((' ', '.')) or re.search(r'[\x00-\x1f<>:"\\|?*]', part)
                or re.fullmatch(r'(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?', part)):
            raise ValueError('Invalid Windows save path.')
    return parts


def _prepare(staged, save, work):
    files, headers = xenia._read(staged, save.title, profile=save.install.profile)
    data = work / 'data'
    meta = work / 'headers'
    meta.mkdir()
    slots, paths = {}, set()
    for rel, payload in files.items():
        parts = _slot_path(rel)
        name = parts[0]
        if rel.casefold() in paths or slots.setdefault(name.casefold(), name) != name:
            raise ValueError('Duplicate Windows save path.')
        paths.add(rel.casefold())
        dest = data.joinpath(*parts)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(payload)
    if set(headers) - set(slots.values()):
        raise ValueError('Xbox 360 header has no matching save.')
    for name in slots.values():
        old = save.headers / (name + '.header')
        if name in headers:
            raw = _header(headers[name], name, save.title)
        elif old.is_file():
            raw = old.read_bytes()
            _header(raw, name, save.title)
        else:
            # Argosy sends no headers. Make a short one so Canary lists the save.
            raw = xenia.make_header(name, save.title)
        (meta / (name + '.header')).write_bytes(raw)
    return len(slots)


def _publish(save, work):
    """Swap both trees on the same volume. Undo a partial pair on a locked file."""
    undo = []
    try:
        for dest, name in ((save.saves, 'data'), (save.headers, 'headers')):
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                old = work / ('old-' + name)
                dest.rename(old)
                undo.append((old, dest))
            (work / name).rename(dest)
            undo.append((dest, work / name))
    except OSError:
        for src, dest in reversed(undo):
            src.rename(dest)
        raise


def restore(manager, rom_id, staged, backups, before):
    if not before or snapshot(manager, rom_id) != before:
        raise ValueError('Xbox 360 profile, game or progress changed during download.')
    user = before.install.profile
    base = before.install.content / user
    with tempfile.TemporaryDirectory(dir=base, prefix='.ludo-') as tmp:
        work = Path(tmp)
        count = _prepare(staged, before, work)
        backup = Path(backups) / 'xbox360' / user / f'{before.title}-{time.time_ns()}'
        for folder in (before.saves, before.headers):
            if folder.is_dir():
                shutil.copytree(folder, backup / folder.relative_to(before.saves.parent))
        if snapshot(manager, rom_id) != before:
            raise ValueError('The Xbox 360 save changed before restore.')
        _publish(before, work)
    return f'{count} Xbox 360 save(s) for {before.title}'
