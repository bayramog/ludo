"""Persistent RetroBat paths for PS2. retroarch.cfg describes the last launch.

See RetroBat-Official/emulatorlauncher: ConfigFile.GetFullPath, Program.cs,
LibRetro.Generator.cs and EsSaveStatesExtensions.GetSavePath. Ludo boots
the emulator directly, so there is no launcher process to apply these paths.
"""
from dataclasses import dataclass
from pathlib import Path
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
        return ET.parse(path).getroot()
    except FileNotFoundError:
        return ET.Element('empty')
    except ET.ParseError as exc:
        raise ValueError(f'Cannot read RetroBat {path.name}.') from exc


def _default_core(home):
    system = _xml(home / 'es_systems.cfg').find("./system[name='ps2']")
    if system is None:
        return None
    first = None
    for emu in system.findall('emulators/emulator'):
        for core in emu.findall('cores/core'):
            pair = (emu.get('name'), core.text)
            first = first or pair
            if core.get('default') in ('true', '1'):
                return pair
    return first


def _state_folder(home, saves, core):
    for emu in _xml(home / 'es_savestates.cfg').findall('emulator'):
        if emu.get('name', emu.findtext('name')) != 'libretro':
            continue
        template = emu.get('directory', emu.findtext('directory')) or '{{system}}'
        default = emu.get('defaultCoreDirectory', emu.findtext('defaultCoreDirectory'))
        if default and _default_core(home) == ('libretro', core):
            template = default
        value = (template.replace('{{system}}', 'ps2').replace('{{emulator}}', 'libretro')
                 .replace('{{core}}', core))
        if '{{' in value:
            raise ValueError('Unsupported RetroBat save state directory template.')
        return _path(value, saves)
    return saves / 'ps2'


@dataclass(frozen=True)
class PS2:
    cards: Path
    states: Path
    home: Path
    bios: Path

    def system_dir(self, rom):
        # Program.cs imports global, system and then per-ROM overrides.
        name = Path(rom).name.replace('=', '').replace('#', '').casefold()
        values = {e.get('name', '').casefold(): e.get('value')
                  for e in _xml(self.home / 'es_settings.cfg').iter()}
        for prefix in (f'ps2["{name}"].', 'ps2.', 'global.', ''):
            key = prefix + 'bios_overrides'
            if key in values:
                if values[key]:
                    override = _path(values[key], self.home.parent)
                    if override.is_dir():
                        return override
                break
        return self.bios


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
    local = root / 'emulationstation'
    config = _config(local / 'emulatorLauncher.cfg')
    if config.get('installpath'):
        local = _folder(config, 'installpath', local, local)
    saves = _folder(config, 'saves', local, local.parent / 'saves')
    home = _folder(config, 'home', local, local / '.emulationstation')
    bios = _folder(config, 'bios', local, local.parent / 'bios')
    if not saves.is_dir():
        raise ValueError('Cannot locate the RetroBat saves folder.')
    if core is None and settings is not None:
        core = settings.get('CoreOverrides', 'ps2', '')
    core = 'pcee2' if core == 'pcee2' else 'pcsx2'
    own = ra._profile_save_dirs()
    cards = saves / 'ps2'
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
    states = states or _state_folder(home, saves, core)
    for path in (cards, states):
        if not path.is_absolute() or not Path(path.anchor).is_dir():
            raise ValueError('RetroBat PS2 drive is unavailable.')
        real = path.resolve()
        if real.is_relative_to(saves.resolve()):
            parts = real.relative_to(saves.resolve()).parts
            if not parts or 'ps2' not in (part.casefold() for part in parts):
                raise ValueError("RetroBat PS2 cannot use another system's folder.")
        if real.is_relative_to((saves / 'ps2' / 'pcsx2' / 'memcards').resolve()):
            raise ValueError('RetroBat shared PCSX2 slots are not a private PS2 save folder.')
    return PS2(cards, states, home, bios)
