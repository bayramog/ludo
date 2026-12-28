"""Persistent RetroBat paths for Windows. retroarch.cfg describes the last launch.

See RetroBat-Official/emulatorlauncher: ConfigFile.GetFullPath, Program.cs,
LibRetro.Generator.cs and EsSaveStatesExtensions.GetSavePath. Ludo boots
the emulator directly, so there is no launcher process to apply these paths.
"""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path, PureWindowsPath
import re
import xml.etree.ElementTree as ET


def installation(exe):
    if isinstance(exe, (str, Path)) and exe:
        folder = Path(exe).parent.parent
        if folder.name.casefold() == 'emulators':
            root = folder.parent.parent if folder.parent.name.casefold() == 'system' else folder.parent
            if (root / 'retrobat.exe').is_file():
                return root.resolve()
    return None


def _config(path):
    values = {}
    try:
        lines = path.read_text(encoding='utf-8-sig').splitlines()
    except FileNotFoundError:
        return values
    for line in lines:
        key, sep, value = line.partition('=')
        if sep and not key.lstrip().startswith(('#', ';')):
            values[key.strip().casefold()] = value.strip().strip('"')
    return values


def _path(value, base):
    path = Path(value.replace('\\', '/'))
    if path.anchor and not path.is_absolute():
        raise ValueError('RetroBat requires a fully qualified path.')
    return (base / path).resolve()


def _folder(values, key, local, default):
    value = values.get(key)
    if not value:
        return default
    for parent in (local, local.parent / 'emulators', local.parent / 'system' / 'emulators',
                   local.parent / 'system'):
        path = _path(value, parent)
        if path.is_dir():
            return path
    raise ValueError(f'RetroBat {key} folder is unavailable. Check emulatorLauncher.cfg.')


def _xml(path):
    try:
        st = path.stat()
    except FileNotFoundError:
        return ET.Element('empty')
    return _document(path, st.st_ino, st.st_mtime_ns, st.st_size)


@lru_cache(maxsize=16)
def _document(path, inode, modified, size):
    # es_systems.cfg can be hundreds of KB. Never cache resolved drive paths.
    try:
        return ET.parse(path).getroot()
    except (ET.ParseError, LookupError) as exc:
        raise ValueError(f'Cannot read RetroBat {path.name}.') from exc


# ES-DE and RetroBat use different system names for some of the same ROMs.
_SYSTEMS = {
    'gc': 'gamecube', 'n3ds': '3ds', 'sfc': 'snes', 'sg-1000': 'sg1000',
    'genesis': 'megadrive', 'segacd': 'megacd', '32x': 'sega32x',
    'atarilynx': 'lynx', 'atarijaguar': 'jaguar', 'atarijaguarcd': 'jaguarcd',
    'atarixe': 'xegs', 'wonderswan': 'wswan', 'wonderswancolor': 'wswanc',
    'plus4': 'cplus4', 'vic20': 'c20', 'cdtv': 'amigacdtv', 'moto': 'thomson',
    'cdimono1': 'cdi', 'amiga': 'amiga500', 'msx': 'msx1', 'ps1': 'psx',
    'turbografx16': 'pcengine', 'virtual-boy': 'virtualboy',
}


def _component(value):
    if (not isinstance(value, str) or not re.fullmatch(r'[\w+.-][\w+. -]*', value)
            or value.startswith('.') or value.endswith(('.', ' '))):
        raise ValueError('Invalid RetroBat system or core name.')
    return value.lower()


def system_name(slug):
    from .sync_core import platform_folder_name
    folder = platform_folder_name(_component(slug))
    return _SYSTEMS.get(folder, folder)


def _option(home, system, rom, key):
    # Program.cs imports global, system, then per-ROM overrides.
    name = Path(rom or '').name.replace('=', '').replace('#', '').casefold()
    values = {e.get('name', '').casefold(): e.get('value')
              for e in _xml(home / 'es_settings.cfg').iter()}
    for prefix in (f'{system}["{name}"].', f'{system}.', 'global.', ''):
        if prefix + key in values:
            return values[prefix + key]
    return None


def _cores(home, system):
    entry = _xml(home / 'es_systems.cfg').find(f"./system[name='{system}']")
    if entry is None:
        return []
    ordered = []
    for emu in entry.findall('emulators/emulator'):
        for core in emu.findall('cores/core'):
            if core.text:
                pair = (emu.get('name'), core.text.strip())
                if core.get('default') in ('true', '1'):
                    ordered.insert(0, pair)
                else:
                    ordered.append(pair)
    return ordered


def _safe(base, relative):
    path = PureWindowsPath(relative)
    if path.anchor or '..' in path.parts or any(c in str(path) for c in '<>:"|?*{}'):
        raise ValueError('Unsafe RetroBat directory template.')
    folder = base.joinpath(*path.parts)
    # The configured root can itself live on another drive. A link or
    # junction below it must not redirect one console onto another.
    if (not folder.is_absolute() or not Path(folder.anchor).is_dir()
            or folder.resolve() != base.resolve().joinpath(*path.parts)
            or (folder.exists() and not folder.is_dir())):
        raise ValueError(f'Unavailable or redirected RetroBat directory: {folder}')
    return folder


# RetroBat LibRetro.Generator.cs, coreNoSavestate (38e8e8f7).
_NO_STATES = frozenset("""
    arduous b2 bennugd boom3 cannonball cemu dice dinothawr doukutsu_rs easyrpg
    emux_gb emux_nes emux_sms freej2me frodo gw lowresnx mame2010 mame2014 mame2016
    melondsds_splitscreen nxengine openlara pd777 pocketcdg retro8 same_cdi scummvm
    superbroswar tyrquake vitaquake2 vitaquake2-rogue vitaquake2-xatrix vitaquake2-zaero
""".split())


def _core_rule(emu, system, core):
    for rule in emu.findall('core'):
        if rule.get('name') == core and rule.get('system', system) == system:
            return rule.attrib
    return {}


def _states_enabled(home, system, core):
    if core in _NO_STATES:
        return False
    for emu in _xml(home / 'es_savestates.cfg').findall('emulator'):
        if emu.get('name', emu.findtext('name')) == 'libretro':
            rule = _core_rule(emu, system, core)
            return rule.get('enabled', emu.get('enabled', 'true')).lower() not in ('false', '0')
    return True


def _state_folder(home, saves, system, core, emulator='libretro'):
    for emu in _xml(home / 'es_savestates.cfg').findall('emulator'):
        if emu.get('name', emu.findtext('name')) != emulator:
            continue
        template = emu.get('directory', emu.findtext('directory')) or '{{system}}'
        default = emu.get('defaultCoreDirectory', emu.findtext('defaultCoreDirectory'))
        if default and _cores(home, system)[:1] == [(emulator, core)]:
            template = default
        template = _core_rule(emu, system, core).get('directory') or template
        value = (template.replace('{{system}}', system).replace('{{emulator}}', emulator)
                 .replace('{{core}}', core))
        parts = PureWindowsPath(value).parts
        if not parts or parts[0].lower() != system:
            raise ValueError('RetroBat states must stay in the selected system folder.')
        return _safe(saves, value)
    return _safe(saves, system)


@dataclass(frozen=True)
class Paths:
    root: Path
    home: Path
    saves: Path
    bios: Path


def paths(root):
    local = root / 'emulationstation'
    config = _config(local / 'emulatorLauncher.cfg')
    if config.get('installpath'):
        local = _folder(config, 'installpath', local, local)
    saves = _folder(config, 'saves', local, local.parent / 'saves')
    home = _folder(config, 'home', local, local / '.emulationstation')
    bios = _folder(config, 'bios', local, local.parent / 'bios')
    if not saves.is_dir():
        raise ValueError('Cannot locate the RetroBat saves folder.')
    return Paths(root, home, saves, bios)


def retroarch_root(ra):
    return installation(getattr(ra, 'retroarch_executable', None))


def _overrides(ra, bat):
    from .sync_core import library_dir
    own = ra._profile_save_dirs()
    if own:
        return own
    custom = {}
    settings = getattr(ra, 'settings', None)
    if settings is not None:
        for kind, key in [('saves', 'save_directory'), ('states', 'state_directory')]:
            value = (settings.get('Download', key, '') or '').strip()
            if not value:
                continue
            folder = Path(value)
            if not folder.is_absolute():
                raise ValueError('Choose an absolute RetroBat save directory.')
            # Older Ludo versions persisted the last system or core here.
            if folder == library_dir() / 'saves':
                continue
            if any(folder.resolve().is_relative_to(base.resolve())
                   for base in (bat.saves, bat.root / 'saves')):
                continue
            custom[kind] = folder
    return custom


def base_dirs(ra):
    """The two collection roots. Neither is an individual game's destination."""
    root = retroarch_root(ra)
    if not root:
        return None
    try:
        bat = paths(root)
        return {'saves': bat.saves, 'states': bat.saves, **_overrides(ra, bat)}
    except (ValueError, OSError):
        return {}  # Never fall back to the previously launched system.


@dataclass(frozen=True)
class Layout:
    saves: Path
    states: Path
    home: Path
    bios: Path
    system: str
    core: str

    @property
    def cards(self):
        return self.saves

    @property
    def states_enabled(self):
        return _states_enabled(self.home, self.system, self.core)

    def accepts_state(self, ra, label):
        if not self.states_enabled:
            return False
        key = str(label or '').strip().lower().removeprefix('libretro.')
        if key in ('', 'unknown', 'retroarch', 'libretro', self.core):
            return True
        return ra.core_library_id(key) == self.core

    def system_dir(self, rom):
        value = _option(self.home, self.system, rom, 'bios_overrides')
        if value:
            override = _path(value, self.home.parent)
            if override.is_dir():
                return override
        if self.core == 'amiberry':
            return _safe(self.bios, self.core)
        return self.bios


def _save_folder(root, system, core):
    # LibRetro.Generator.cs: MAME uses the common root; Dolphin sorts
    # by library name. Pass the effective directory and disable re-sorting.
    if core == 'mame':
        return root
    folder = {'amiberry': 'LR-amiberry', 'dolphin': 'dolphin-emu'}.get(core)
    return _safe(root, f'{system}/{folder}' if folder else system)


def preferred(ra, slug, rom, available):
    root = retroarch_root(ra)
    if not root or not slug:
        return None
    bat = paths(root)
    system = system_name(slug)
    value = _option(bat.home, system, rom, 'core')
    if value in available and _option(bat.home, system, rom, 'emulator') in (None, 'libretro'):
        return value
    return next((c for emu, c in _cores(bat.home, system)
                 if emu == 'libretro' and c in available), None)


def for_game(ra, game, core=None):
    from .sync_core import _platform_of
    game = game or {}
    slug = game.get('platform_slug') or _platform_of(game)
    if slug == 'ps2' or _platform_of(game) == 'ps2':
        return ps2(ra, core)
    root = retroarch_root(ra)
    if not root:
        return None
    rom = game.get('local_path') or game.get('file_name')
    slug = slug or ra._system_slug_from_path(rom)
    system = system_name(_platform_of(game) or slug)
    bat = paths(root)
    custom = _overrides(ra, bat)
    if not core:
        core, _ = ra.suggest_core_for_platform(
            game.get('platform') or game.get('platform_name') or slug,
            system_slug=ra._system_slug_from_path(rom) or slug,
            platform_slug=slug, rom_path=rom)
    if not core or core.startswith('standalone:'):
        # A different computer's emulator label cannot select a local core.
        core = next((c for emu, c in _cores(bat.home, system) if emu == 'libretro'), None)
    core = _component(core)
    saves = _save_folder(custom.get('saves', bat.saves), system, core)
    states = _state_folder(bat.home, custom.get('states', bat.saves), system, core)
    return Layout(saves, states, bat.home, bat.bios, system, core)


def ps2(ra, core=None, *, executable=None):
    """Return None for a regular Windows install. Resolve fresh on each operation."""
    settings = getattr(ra, 'settings', None)
    exes = [getattr(ra, 'retroarch_executable', None), executable]
    if settings is not None and hasattr(settings, 'get'):
        exes.extend(settings.get('Emulators', key, '') for key in ('pcsx2_path', 'armsx2_path'))
    roots = {root for exe in exes if (root := installation(exe))}
    if not roots:
        return None
    if len(roots) != 1:
        raise ValueError('Choose PS2 emulators from the same RetroBat installation.')
    root = roots.pop()
    bat = paths(root)
    saves, home, bios = bat.saves, bat.home, bat.bios
    if core is None and settings is not None:
        core = settings.get('CoreOverrides', 'ps2', '')
    core = 'pcee2' if core == 'pcee2' else 'pcsx2'
    own = ra._profile_save_dirs()
    cards = _safe(saves, 'ps2')
    states = None
    if own:
        cards, states = own['saves'] / 'ps2', own['states'] / 'ps2'
    elif settings is not None:
        from .sync_core import library_dir
        # Older Ludo versions persisted the detected RetroArch folder. Any
        # foreign system below RetroBat's save root belongs to that system.
        def custom_folder(key):
            value = (settings.get('Download', key, '') or '').strip()
            if not value:
                return None
            path = Path(value)
            if path == library_dir() / 'saves':
                return None
            if any(path.is_relative_to(base) for base in (saves, root / 'saves')):
                return path if path.is_relative_to(saves / 'ps2') else None
            return path

        cards = custom_folder('save_directory') or cards
        states = custom_folder('state_directory')
    states = states or _state_folder(home, saves, 'ps2', core)
    for path in (cards, states):
        if not path.is_absolute() or not Path(path.anchor).is_dir():
            raise ValueError('RetroBat PS2 drive is unavailable.')
        real = path.resolve()
        if path.is_relative_to(saves) and real != saves.resolve() / path.relative_to(saves):
            raise ValueError('Redirected RetroBat PS2 folder.')
        if real.is_relative_to(saves.resolve()):
            parts = real.relative_to(saves.resolve()).parts
            if not parts or parts[0].casefold() != 'ps2':
                raise ValueError("RetroBat PS2 cannot use another system's folder.")
        if real.is_relative_to((saves / 'ps2' / 'pcsx2' / 'memcards').resolve()):
            raise ValueError('RetroBat shared PCSX2 slots are not a private PS2 save folder.')
    return Layout(cards, states, home, bios, 'ps2', core)


def _folders(root):
    if root.is_dir():
        for directory in root.iterdir():
            if (directory.is_dir() and not directory.is_symlink()
                    and directory.resolve() == root.resolve() / directory.name):
                yield directory


def scan_roots(ra):
    """Flat, system-owned folders only. Do not recursively scan a console disk."""
    root = retroarch_root(ra)
    if not root:
        return None
    found = {}
    try:
        bat = paths(root)
        bases = {'saves': bat.saves, 'states': bat.saves, **_overrides(ra, bat)}
        systems = {s.findtext('name') for s in _xml(bat.home / 'es_systems.cfg').findall('system')}
        existing = {d.name for base in set(bases.values()) for d in _folders(base)}
        # Walk only the cores listed for this system and actual state folders.
        # Probing every installed core for every system is costly on USB drives.
        for name in sorted(existing):
            if name == 'ps2' or (systems and name not in systems):
                continue  # PS2 also checks standalone slots and explicit Ludo overrides.
            try:
                system = _component(name)
                if system in ('ps3', 'ps4', 'psvita', 'xbox', 'xbox360', 'switch'):
                    continue  # Dedicated readers own the complete console store.
                folder = _safe(bases['saves'], system)
                if folder.is_dir():
                    found['saves', folder] = system
                    if system.startswith('amiga'):
                        extra = _save_folder(bases['saves'], system, 'amiberry')
                        if extra.is_dir():
                            found['saves', extra] = system
                    if system == 'gamecube':
                        # Dolphin's shared cards are never plain saves. Only
                        # the per-game .gci files inside a card folder qualify.
                        gc = _safe(folder, 'dolphin-emu/User/GC')
                        for region in _folders(gc):
                            for card in _folders(region):
                                if card.name.startswith('Card '):
                                    found['saves', card] = system
                parent = _safe(bases['states'], system)
                if not parent.is_dir():
                    continue
                cores = {c for e, c in _cores(bat.home, system) if e == 'libretro'}
                cores.update(d.name[9:] for d in _folders(parent)
                             if d.name.startswith('libretro.'))
                for core in cores or {system}:
                    if not _states_enabled(bat.home, system, core):
                        continue
                    dest = _state_folder(bat.home, bases['states'], system, _component(core))
                    if dest.is_dir():
                        found['states', dest] = system
            except (ValueError, OSError):
                continue
    except (ValueError, OSError):
        return {}
    return found


def owner(ra, path):
    """Identify the system before matching a filename, including watcher events."""
    if not retroarch_root(ra):
        return None
    if path.is_symlink() or path.stat().st_nlink != 1:
        return ''
    if path.suffix.lower() == '.ps2' or 'ps2' in path.parts:
        layout = ps2(ra)
        if layout and path.parent in (layout.saves, layout.states):
            return 'ps2'
    roots = base_dirs(ra)
    kind = 'states' if re.search(r'\.state(?:\d+|\.auto)?$', path.name, re.I) else 'saves'
    base = roots.get(kind)
    if not base or not path.parent.is_relative_to(base):
        return ''
    parts = path.parent.relative_to(base).parts
    if not parts or parts[0].lower() == 'ps2':
        return ''
    system = _component(parts[0])
    if _safe(base, path.parent.relative_to(base)) != path.parent:
        return ''
    return system


def target(directory, name):
    if (not name or PureWindowsPath(name).name != name or name.endswith(('.', ' '))
            or any(ch in name for ch in '<>:"|?*') or any(ord(ch) < 32 for ch in name)
            or re.fullmatch(r'(?:con|prn|aux|nul|com[1-9]|lpt[1-9])', name.split('.')[0], re.I)
            or PureWindowsPath(name).suffix.lower() in ('.ps2', '.raw', '.mcd')):
        raise ValueError('Invalid RetroBat save name.')
    path = directory / name
    if (not path.name or path.name in ('.', '..') or path.is_symlink()
            or (path.exists() and (not path.is_file() or path.stat().st_nlink != 1))):
        raise ValueError('Unsafe RetroBat save target.')
    return path


def monitor_roots(ra):
    from . import windows_pcsx2
    roots = scan_roots(ra)
    ps = windows_pcsx2.retrobat_dirs(ra)
    if roots is None and ps is None:
        return None
    result = dict(roots or {})
    for kind, path in (ps or {}).items():
        if roots is None or path.is_dir() or ps['saves'].is_dir():
            result[kind, path] = 'ps2'
    return result


def managed(ra, game):
    if retroarch_root(ra):
        return True
    from . import sync_core, windows_pcsx2
    return (sync_core._platform_of(game) == 'ps2'
            and windows_pcsx2.retrobat_dirs(ra) is not None)


def matches(game, system):
    from .sync_core import _platform_of
    try:
        return system_name(_platform_of(game)) == system
    except ValueError:
        return False


# emulatorLauncher/Generators/*.Generator.cs. The settings directory often
# stays beside the executable. These are the individual storage roots, not
# permission to upload a whole memory stick, NAND, profile or disk.
_STORES = {
    'cemu': 'wiiu/cemu/mlc01',
    'ryujinx': 'switch/ryujinx/portable',
    'rpcs3': 'ps3/rpcs3/dev_hdd0',
    'xenia': 'xbox360/xenia/content',
    'xemu': 'xbox',
    'vita3k': 'psvita/vita3k',
    'ppsspp': 'psp/SAVEDATA',
    'shadps4': 'ps4/shadps4/home',
}


def storage(key, exe, rom=None):
    """None means this generator would keep the emulator's native location."""
    root = installation(exe)
    if not root or key not in _STORES:
        return None
    bat = paths(root)
    if key == 'vita3k':
        portable = Path(exe).parent / 'portable'
        if portable.is_dir() and any(portable.iterdir()):
            return _safe(portable, 'fs')
        value = _option(bat.home, 'psvita', rom, 'vita3k_pref_path')
        if value:
            return _path(value, Path(exe).parent)
    folder = _safe(bat.saves, _STORES[key])
    if key == 'ryujinx' and not folder.is_dir():
        if not (Path(exe).parent / 'portable').is_dir():
            raise ValueError('Start Ryujinx in RetroBat first to initialize its portable profile.')
        return None
    if key == 'cemu' and not folder.is_dir():
        return None
    if key == 'rpcs3' and not folder.parent.is_dir():
        return Path(exe).parent / 'dev_hdd0'
    return folder


def reader(ra, key, rom=None):
    """Pair a save-only adapter to this installation, never to another drive."""
    from . import switch_emulators
    settings = getattr(ra, 'settings', None)
    custom = switch_emulators.setting(f'{key}_data_dir', settings)
    if custom or (hasattr(ra, '_profile_save_dirs') and ra._profile_save_dirs()):
        return None
    root = retroarch_root(ra)
    exe = switch_emulators.setting(f'{key}_path', settings)
    if exe:
        if not Path(exe).is_file() or (root and root != installation(exe)):
            return None
    elif root:
        from .windows_emulators import READERS
        _, stems = READERS[key]
        binaries = {stem.casefold() + '.exe' for stem in stems}
        for base in (root / 'emulators', root / 'system/emulators'):
            folder = _safe(base, key)
            if folder.is_dir():
                exe = next((p for p in folder.iterdir() if p.name.casefold() in binaries
                            and p.is_file() and not p.is_symlink()), None)
                if exe:
                    break
    return storage(key, exe, rom) if exe else None


def validate_eden(data, nand, configured, rom=None):
    # Eden has no -r. A direct start would read qt-config.ini even when
    # RetroBat would regenerate it with another SaveDir. Never edit the INI.
    if data.name.lower() != 'user':
        return
    root = installation(data.parent / 'eden.exe')
    if not root:
        return
    bat = paths(root)
    shared = _option(bat.home, 'switch', rom, 'yuzu_mutualize')
    expected = _safe(bat.saves, 'switch') if (shared or '').lower() in ('1', 'true', 'yes') else nand
    if configured.resolve() != expected.resolve():
        raise ValueError('Eden save folder differs from RetroBat. Start the game in RetroBat first.')


def identity(path):
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


def channel_guard(ra, game, kind, path):
    """Recheck the selected game and local progress after a network read."""
    if not retroarch_root(ra):
        return None
    before = identity(path)
    folder = identity(path.parent)

    def unchanged():
        try:
            layout = for_game(ra, game) if game else None
            if not layout or (kind == 'saves' and layout.core == 'mame'):
                return False
            if kind == 'states' and not layout.states_enabled:
                return False
            directory = layout.states if kind == 'states' else layout.saves
            return (target(directory, path.name) == path and identity(path) == before
                    and (not folder or (identity(path.parent) or ())[:2] == folder[:2]))
        except (OSError, ValueError):
            return False

    return unchanged


def download(dest, current, fetch):
    """Publish only if the settings, volume and previous local file still match."""
    import shutil
    import tempfile

    if current() != dest:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    volume = identity(dest.parent)[:2]
    before = identity(dest)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix='.ludo-') as staging:
        pending = Path(staging) / dest.name
        if not fetch(pending) or not pending.is_file():
            return False
        if current() != dest or identity(dest.parent)[:2] != volume or identity(dest) != before:
            return False
        if before:
            backup = Path(staging) / (dest.name + '.backup')
            shutil.copy2(dest, backup)
            if current() != dest or identity(dest) != before:
                return False
            backup.replace(dest.with_name(dest.name + '.backup'))
        pending.replace(dest)
        return True


def transfer(client, dest, current, kind, save_id, device_id, *, session_id=None,
             rom_id=None, fallback_url=None, original=None, convert=None):
    """Keep RomM's device baseline unchanged until a staged file lands."""
    from .sync_core import RomMClient

    def fetch(pending):
        raw = pending
        if convert:
            raw = target(pending.parent / 'source', original)
            raw.parent.mkdir()
        if save_id is not None:
            ok = client.download_save_by_id(save_id, kind, raw, fallback_url=fallback_url,
                                            session_id=session_id)
        elif rom_id is not None and kind == 'saves':
            ok = client.download_save(rom_id, kind, raw, None)
        else:
            return False
        return ok and (not convert or convert(raw, pending))

    if not download(dest, current, fetch):
        return False
    if device_id and save_id is not None:
        client.confirm_save_downloaded(save_id, kind, device_id,
                                       content_hash=RomMClient.compute_content_hash(dest))
    return True
