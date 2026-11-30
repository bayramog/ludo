"""Ordinary Play through RetroBat's launcher, inventory, and save layout.

This binds a selected or discovered RetroBat root, resolves the frontend's
emulator/core choices, and describes where simple per-file saves live. It
does not write RetroBat configuration, and it does not bulk-copy shared
containers (NAND, memory cards, HDD images). Those need format-aware
adapters and are left as explicit extension points.
"""
from __future__ import annotations

import os
import time
import threading
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from . import retrobat as R
from .retrobat_launcher import HARDWARE_EMULATORS, HARDWARE_SYSTEMS, LaunchContext

# Systems whose RetroBat folder usually holds one file per game (SRAM / state).
# Shared or container layouts are listed separately and must not be bulk-copied.
SIMPLE_FILE_SYSTEMS = frozenset("""
gb gbc gba gb2players gbc2players gba2players nes fds snes snes-msu1
megadrive megadrive-msu gamegear mastersystem sega32x sg1000
ngp ngpc lynx wonderswan wswan wswanc virtualboy
atari2600 atari7800 gameandwatch gw pokemini
pcengine supergrafx
""".split())

# Emulators (and their RetroBat folder names) whose storage is a shared
# container or card. Discovery may list the folder; bulk upload/download
# must not walk it. Format-aware adapters hook here later.
SHARED_CONTAINER_EMULATORS = frozenset("""
dolphin dolphin-emu dolphin-triforce cemu ryujinx yuzu eden sudachi citron
azahar azahar-plus citra lime3ds mandarine
rpcs3 shadps4
pcsx2 pcsx2-16 pcsx2x6 duckstation
ppsspp vita3k
xemu xemu-chihiro xenia xenia-canary xenia-edge xenia-manager
redream flycast demul
""".split())

SHARED_CONTAINER_SYSTEMS = frozenset("""
gamecube wii wiiu triforce switch
3ds nds
psx ps2 ps3 ps4 psp psvita
xbox xbox360 chihiro
dreamcast naomi naomi2 atomiswave
""".split())


def discover_root(paths, *, environ=None) -> Path | None:
    """Return the unique RetroBat root implied by library paths or env.

    `LUDO_RETROBAT_ROOT` still wins when it points at a real installation.
    Otherwise the ROM/save/BIOS folders are walked up to a RetroBat root.
    Zero or several surviving roots mean no automatic bind (the user must
    pick one); this never silently chooses a different drive.
    """
    environ = os.environ if environ is None else environ
    explicit = (environ.get('LUDO_RETROBAT_ROOT') or '').strip()
    if explicit:
        try:
            return Path(R.inspect_installation(explicit).root)
        except (R.RetroBatError, OSError):
            return None
    roots = R.retrobat_roots_from_paths(paths)
    surviving = []
    for root in roots:
        try:
            surviving.append(Path(R.inspect_installation(root).root))
        except (R.RetroBatError, OSError):
            continue
    unique = []
    seen = set()
    for root in surviving:
        key = os.path.normcase(str(root))
        if key not in seen:
            seen.add(key)
            unique.append(root)
    if len(unique) == 1:
        return unique[0]
    return None


def bind_installation(root: str | Path) -> R.RetroBatInstallation:
    return R.inspect_installation(root)


def _systems_file(installation: R.RetroBatInstallation) -> Path:
    return Path(installation.home) / 'es_systems.cfg'


def _settings_file(installation: R.RetroBatInstallation) -> Path:
    return Path(installation.home) / 'es_settings.cfg'


def _system_nodes(installation: R.RetroBatInstallation) -> dict[str, ET.Element]:
    root = R._xml(_systems_file(installation), 'systemList')
    out = {}
    for node in root.findall('system'):
        name = node.findtext('name')
        if name:
            out[name] = node
    # Partial overrides may replace the emulator list for a system.
    home = Path(installation.home)
    try:
        overrides = sorted(
            p for p in home.iterdir()
            if p.name.lower().startswith('es_systems_') and p.name.lower().endswith('.cfg'))
    except OSError:
        overrides = []
    for override in overrides:
        try:
            for node in R._xml(override, 'systemList').findall('system'):
                name = node.findtext('name')
                if name and node.find('emulators') is not None and len(node.find('emulators')):
                    if name in out and out[name].find('emulators') is not node.find('emulators'):
                        # Keep the base node; resolve_game already rejects
                        # conflicting overrides. For Play we prefer the
                        # override when only one override file lists emulators.
                        out[name] = node
                    else:
                        out[name] = node
        except R.RetroBatError:
            continue
    return out


def system_for_game(installation: R.RetroBatInstallation, rom_path, slug=None) -> str:
    """Map a downloaded ROM (and optional RomM slug) to a RetroBat system name."""
    nodes = _system_nodes(installation)
    rom = Path(rom_path)
    try:
        rom = rom.resolve()
    except OSError:
        rom = Path(rom_path)
    roms_root = Path(installation.paths['roms'])
    try:
        rel = rom.resolve().relative_to(Path(roms_root).resolve())
        candidate = rel.parts[0] if rel.parts else ''
        if candidate in nodes:
            return candidate
    except (OSError, ValueError, RuntimeError):
        pass
    from .sync_core import platform_folder_candidates
    for name in platform_folder_candidates(slug):
        if name in nodes:
            return name
        lower = (name or '').lower()
        if lower in nodes:
            return lower
    if slug and slug in nodes:
        return slug
    raise R.RetroBatError(
        f'No RetroBat system matches this game ({slug or rom_path})')


def _emulator_entries(node: ET.Element) -> list[tuple[str, list[str]]]:
    emulators = node.find('emulators')
    if emulators is None:
        return []
    out = []
    for emu in emulators.findall('emulator'):
        name = emu.get('name') or ''
        cores = [c.text or '' for c in emu.findall('cores/core')]
        out.append((name, cores))
    return out


def _effective_choices(installation: R.RetroBatInstallation, system: str,
                       rom_path: Path, node: ET.Element, settings=None) -> tuple[str, str]:
    entries = _emulator_entries(node)
    if not entries:
        raise R.RetroBatError(f'No emulator inventory for {system}')
    default_emu, default_cores = entries[0]
    default_core = default_cores[0] if default_cores else ''
    if settings is None:
        try:
            effective = R._settings(_settings_file(installation))
        except R.RetroBatError:
            effective = {}
    else:
        effective = settings
    game_key = rom_path.name.replace('=', '').replace('#', '').lower()
    merged = {}
    for prefix in ('global.', system.lower() + '.',
                   f'{system.lower()}["{game_key}"].'):
        merged.update({k[len(prefix):]: v for k, v in list(effective.items())
                       if k.startswith(prefix)})
    emulator = merged.get('emulator') or default_emu
    if 'core' in merged:
        core = merged['core']
    else:
        cores = next((c for n, c in entries if n == emulator), default_cores)
        core = cores[0] if cores else ''
    names = [n for n, _ in entries]
    if emulator not in names:
        raise R.RetroBatError(
            f'Selected RetroBat emulator {emulator!r} is not in es_systems for {system}')
    cores = next(c for n, c in entries if n == emulator)
    if cores and core not in cores:
        raise R.RetroBatError(
            f'Selected RetroBat core {core!r} is not in es_systems for {system}/{emulator}')
    if system not in HARDWARE_SYSTEMS or emulator not in HARDWARE_EMULATORS:
        raise R.RetroBatError('This RetroBat runtime is outside the hardware-emulation scope')
    return emulator, core


def write_gameinfo(rom_path: Path, dest_dir: Path) -> Path:
    """Write a one-game gameList XML under Ludo's own directory, never RetroBat."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        prefix='ludo-gameinfo-', suffix='.xml', dir=str(dest_dir),
        delete=False)
    path = Path(rom_path).resolve()
    game = ET.Element('game')
    ET.SubElement(game, 'path').text = str(path)
    ET.SubElement(game, 'name').text = path.stem
    root = ET.Element('gameList')
    root.append(game)
    tree = ET.ElementTree(root)
    try:
        tree.write(handle, encoding='utf-8', xml_declaration=True)
        handle.flush()
        os.fsync(handle.fileno())
    finally:
        handle.close()
    return Path(handle.name)


def build_launch_context(installation: R.RetroBatInstallation, rom_path,
                         slug=None, *, gameinfo_dir: Path,
                         controllers=None) -> LaunchContext:
    """Frontend-equivalent Play context from es_systems / es_settings.

    When ``controllers`` is omitted, connected gamepads are enumerated in
    EmulationStation order so emulatorLauncher receives the same -pN* pairs
    ES would send. Pass an explicit tuple (including empty) to disable
    enumeration, as tests do.
    """
    rom = Path(rom_path).resolve(strict=True)
    system = system_for_game(installation, rom, slug)
    node = _system_nodes(installation)[system]
    emulator, core = _effective_choices(installation, system, rom, node)
    gameinfo = write_gameinfo(rom, Path(gameinfo_dir))
    if controllers is None:
        from .retrobat_controllers import enumerate_connected_controllers
        controllers = enumerate_connected_controllers(installation)
    return LaunchContext(
        system=system, emulator=emulator, core=core, rom=str(rom),
        gameinfo=str(gameinfo), systems_file=str(_systems_file(installation)),
        controllers=tuple(controllers),
    )


def context_dict(context: LaunchContext) -> dict:
    from dataclasses import asdict
    data = asdict(context)
    data['controllers'] = list(data['controllers'])
    return data


def _emulator_folder_name(emulator: str) -> str:
    return 'retroarch' if emulator == 'libretro' else emulator


def emulator_is_installed(installation: R.RetroBatInstallation, emulator: str) -> bool:
    folder = Path(installation.paths['emulators']) / _emulator_folder_name(emulator)
    if not folder.is_dir():
        return False
    # A present folder with at least one file or nested exe is enough to
    # report "installed". We do not execute anything here.
    try:
        next(folder.iterdir())
        return True
    except (StopIteration, OSError):
        return folder.is_dir()


_INVENTORY_CACHE: dict[tuple, dict] = {}
_INVENTORY_LOCK = threading.Lock()
_INVENTORY_TTL_S = 30.0
_INVENTORY_BY_ROOT: dict[str, tuple[float, dict]] = {}
_INVENTORY_FLIGHT: tuple | None = None


def _inventory_cache_key(installation: R.RetroBatInstallation):
    home = Path(installation.home)
    systems = home / 'es_systems.cfg'
    settings = home / 'es_settings.cfg'
    def _mtime(path: Path) -> float:
        try:
            return path.stat().st_mtime
        except OSError:
            return 0.0
    return (str(installation.root), _mtime(systems), _mtime(settings),
            str(installation.paths.get('emulators', '')))


def inventory(installation: R.RetroBatInstallation, *, refresh: bool = False,
              timeout: float | None = None) -> dict:
    """Cheap Ready-to-go / per-system status from es_systems + emulators\\.

    The uncached build does not hold the inventory lock, so a hung XML
    read cannot stall later callers. Concurrent callers share one build
    (single-flight). A short per-root TTL avoids re-statting the SD
    card on every UI poll.
    """
    global _INVENTORY_FLIGHT
    root_key = os.path.normcase(str(installation.root))
    now = time.monotonic()
    if not refresh:
        with _INVENTORY_LOCK:
            packed = _INVENTORY_BY_ROOT.get(root_key)
            if packed and now - packed[0] < _INVENTORY_TTL_S:
                return packed[1]
        key = _inventory_cache_key(installation)
        cached = _INVENTORY_CACHE.get(key)
        if cached is not None:
            with _INVENTORY_LOCK:
                _INVENTORY_BY_ROOT[root_key] = (time.monotonic(), cached)
            return cached
    else:
        key = _inventory_cache_key(installation)

    owner = False
    ev: threading.Event | None = None
    with _INVENTORY_LOCK:
        if not refresh:
            packed = _INVENTORY_BY_ROOT.get(root_key)
            if packed and time.monotonic() - packed[0] < _INVENTORY_TTL_S:
                return packed[1]
            cached = _INVENTORY_CACHE.get(key)
            if cached is not None:
                _INVENTORY_BY_ROOT[root_key] = (time.monotonic(), cached)
                return cached
        if _INVENTORY_FLIGHT is not None:
            ev = _INVENTORY_FLIGHT[1]
        else:
            ev = threading.Event()
            _INVENTORY_FLIGHT = (key, ev)
            owner = True

    if not owner:
        ev.wait(timeout)
        cached = _INVENTORY_CACHE.get(key)
        if cached is not None:
            return cached
        with _INVENTORY_LOCK:
            packed = _INVENTORY_BY_ROOT.get(root_key)
        if packed:
            return packed[1]
        if timeout is not None:
            raise TimeoutError('RetroBat inventory did not finish')
        raise RuntimeError('RetroBat inventory failed')

    try:
        result = _inventory_uncached(installation, key)
        with _INVENTORY_LOCK:
            _INVENTORY_CACHE[key] = result
            _INVENTORY_BY_ROOT[root_key] = (time.monotonic(), result)
        return result
    finally:
        with _INVENTORY_LOCK:
            if _INVENTORY_FLIGHT is not None and _INVENTORY_FLIGHT[1] is ev:
                _INVENTORY_FLIGHT = None
        ev.set()

def _inventory_uncached(installation: R.RetroBatInstallation, key) -> dict:
    nodes = _system_nodes(installation)
    try:
        settings = R._settings(_settings_file(installation))
    except R.RetroBatError:
        settings = {}
    systems = []
    installed, missing = set(), set()
    for name, node in nodes.items():
        entries = _emulator_entries(node)
        if not entries:
            systems.append({'name': name, 'emulator': '', 'core': '',
                            'playable': False, 'reason': 'no emulator in es_systems'})
            continue
        emulator, cores = entries[0]
        try:
            emulator, core = _effective_choices(
                installation, name, Path('.'), node, settings=settings)
        except R.RetroBatError:
            core = cores[0] if cores else ''
        present = emulator_is_installed(installation, emulator)
        (installed if present else missing).add(emulator)
        systems.append({
            'name': name,
            'emulator': emulator,
            'core': core,
            'playable': present and name in HARDWARE_SYSTEMS
            and emulator in HARDWARE_EMULATORS,
        })
    result = {
        'root': installation.root,
        'version': installation.version,
        'launcher': Path(installation.launcher).is_file(),
        'saves': installation.paths.get('saves', ''),
        'emulators_dir': installation.paths.get('emulators', ''),
        'systems': systems,
        'emulators_installed': sorted(installed),
        'emulators_missing': sorted(missing),
        'playable_systems': [s['name'] for s in systems if s['playable']],
    }
    _INVENTORY_CACHE[key] = result
    return result


def system_is_playable(status: dict, slug=None, system=None) -> bool | None:
    """True/False when this inventory knows the system; None if it does not."""
    if not status or not status.get('systems'):
        return None
    from .sync_core import platform_folder_candidates
    names = {s['name']: s for s in status['systems']}
    for candidate in ((system,) if system else ()) + tuple(platform_folder_candidates(slug)):
        if candidate in names:
            return bool(names[candidate]['playable'])
        if candidate and candidate.lower() in names:
            return bool(names[candidate.lower()]['playable'])
    return None


def save_sync_policy(system: str, emulator: str | None = None) -> str:
    """'simple-files', 'shared-container', or 'unknown'.

    `shared-container` is an extension point for format-aware adapters.
    Those adapters are a separate task; this module only refuses bulk copy.
    """
    system = (system or '').lower()
    emulator = (emulator or '').lower()
    if system in SHARED_CONTAINER_SYSTEMS or emulator in SHARED_CONTAINER_EMULATORS:
        return 'shared-container'
    if system in SIMPLE_FILE_SYSTEMS:
        return 'simple-files'
    return 'unknown'


def normalized_save_root(saves_root: Path) -> str:
    """Stable prefix for save-tree comparisons; does not hit the filesystem."""
    return os.path.normcase(os.path.normpath(str(saves_root)))


def should_skip_save_scan(path: Path, saves_root: Path, *, root_key: str | None = None) -> bool:
    """True when this folder under saves\\ is a shared container or unknown tree.

    Compare normalized prefixes. Do not Path.resolve each candidate: on a
    slow volume that stalled every status poll.
    """
    root_s = root_key if root_key is not None else normalized_save_root(saves_root)
    path_s = os.path.normcase(os.path.normpath(str(path)))
    sep = os.sep
    if path_s == root_s:
        return False
    if not path_s.startswith(root_s + sep):
        return False
    parts = path_s[len(root_s) + 1:].split(sep)
    if not parts or not parts[0]:
        return False
    top = parts[0].lower()
    policy = save_sync_policy(top, top)
    # Only simple per-file systems are safe to walk. Unknown trees (MAME NVRAM,
    # etc.) and shared containers stay out of bulk discovery.
    if policy != 'simple-files':
        return True
    if any(part.lower() in SHARED_CONTAINER_EMULATORS for part in parts):
        return True
    return False


def simple_save_dir(installation: R.RetroBatInstallation, system: str) -> Path:
    return Path(installation.paths['saves']) / system


def apply_save_roots(interface, installation: R.RetroBatInstallation) -> None:
    """Point discovery at RetroBat's saves\\ tree, ignoring stale retroarch.cfg."""
    saves = Path(installation.paths['saves'])
    interface.save_dirs = {'saves': saves, 'states': saves}
    interface._effective_save_roots = {
        'retrobat': {'saves': saves, 'states': saves}
    }
    interface._retrobat_saves_root = saves
    # Recursive watchers and bulk scans must not enter NAND/memcard/unknown
    # trees. Only existing simple-file system folders are watched.
    watch = []
    try:
        for child in saves.iterdir():
            if child.is_dir() and save_sync_policy(child.name, child.name) == 'simple-files':
                watch.append(child)
    except OSError:
        watch = []
    interface._save_watch_dirs = watch
