"""Opt-in native artifact resolution using the selected installation's config.

This is not a production capability gate or a RomM wire-format change. Callers
must supply the post-generator config, exact runtime version and complete
content ownership inventory; launch argv alone does not establish these facts.
"""

import configparser
import json
from pathlib import Path, PurePosixPath
import re
import tomllib

from .installations import InstallationProfile
from .retrobat_launcher import LaunchContext
from .save_adapters import FileSaveAdapter, SaveIdentity, _is_link, portable_member


MEDNAFEN_CORES = {
    'gamegear': 'gg', 'gb': 'gb', 'gba': 'gba', 'gbc': 'gbc', 'lynx': 'lynx',
    'mastersystem': '', 'megadrive': '', 'nes': '', 'ngp': 'ngp', 'ngpc': 'ngp',
    'pcengine': 'pce', 'snes': 'snes', 'supergrafx': 'pce',
    'wswan': 'wswan', 'wswanc': 'wswan',
}

LAYOUTS = {
    'mgba': {
        'version': '0.10.5', 'config': 'config.ini',
        'systems': frozenset(('gb', 'gba', 'gbc', 'sgb')),
        'state': (0, 9, '.ss{slot}'),
        'saves': {'battery': '.sav'},
    },
    'mesen': {
        'version': '2.1.1', 'config': 'settings.json',
        'systems': frozenset(('fds', 'gb', 'gba', 'gbc', 'mastersystem', 'nes',
                              'pcengine', 'pcenginecd', 'sgb', 'snes', 'supergrafx')),
        'state': (1, 7, '_{slot}.mss'),
        'save_systems': frozenset(('nes', 'fds')),
        'saves': {'battery': '.sav', 'chr-battery': '.chr.sav',
                  'disk-patch': '.ips', 'chr-disk-patch': '.chr.ips'},
    },
    'melonds': {
        'version': '1.0', 'config': 'melonDS.toml',
        'systems': frozenset(('nds',)),
        'state': (1, 8, '.ml{slot}'),
        'saves': {'battery': '.sav'},
    },
    'mednafen': {
        'version': '1.32.1', 'config': 'mednafen.cfg',
        'systems': frozenset(MEDNAFEN_CORES), 'cores': MEDNAFEN_CORES,
        'state': (0, 9, '.mc{slot}'),
        'save_systems': frozenset(('gamegear', 'gb', 'gba', 'gbc',
                                   'mastersystem', 'megadrive', 'nes',
                                   'ngp', 'ngpc', 'wswan', 'wswanc')),
        'saves': {'battery': '.sav'},
        'components': {
            'gba': {'battery': '.sav', 'eeprom': '.eep'},
            'ngp': {'flash': '.flash'}, 'ngpc': {'flash': '.flash'},
            'wswan': {'battery': '.sav', 'flash': '.flash'},
            'wswanc': {'battery': '.sav', 'flash': '.flash'},
        },
    },
}

CONTENT_SUFFIXES = {
    'gb': ('.gb',), 'gba': ('.gba',), 'gbc': ('.gbc', '.gb'), 'sgb': ('.gb',),
    'nds': ('.nds',), 'nes': ('.nes',), 'fds': ('.fds',),
    'snes': ('.sfc', '.smc'), 'mastersystem': ('.sms',),
    'pcengine': ('.pce',), 'supergrafx': ('.pce',), 'pcenginecd': ('.cue',),
    'gamegear': ('.gg',), 'lynx': ('.lnx',),
    'megadrive': ('.md', '.gen'), 'ngp': ('.ngp', '.ngc'),
    'ngpc': ('.ngc', '.ngp'), 'wswan': ('.ws',), 'wswanc': ('.wsc', '.ws'),
}


def _directories(emulator, config_file):
    if emulator == 'mgba':
        parser = configparser.ConfigParser(interpolation=None)
        parser.optionxform = str
        parser.read_string('[General]\n' + config_file.read_text(encoding='utf-8-sig'))
        if parser.defaults():
            raise ValueError('mGBA config has non-native DEFAULT inheritance')
        section = parser['ports.qt']
        player = section.get('savePlayerId', parser['General'].get('savePlayerId', '0'))
        if int(player) > 1:
            raise NotImplementedError('mGBA multiplayer save ownership is unknown')
        return section['savegamePath'], section['savestatePath']
    if emulator == 'mednafen':
        settings = {}
        for line in config_file.read_text(encoding='utf-8-sig').splitlines():
            line = line.strip()
            if not line or line.startswith(';'):
                continue
            key, value = line.split(None, 1)
            if key in settings:
                raise ValueError('Duplicate effective Mednafen setting')
            settings[key] = value
        if (settings['filesys.fname_sav'] != '%f.%x'
                or settings['filesys.fname_state'] != '%f.%X'):
            raise NotImplementedError('Mednafen hash/template identity is unresolved')
        if not -1 <= int(settings['filesys.state_comp_level']) <= 9:
            raise ValueError('Invalid Mednafen state compression level')
        return settings['filesys.path_sav'], settings['filesys.path_state']
    if emulator == 'mesen':
        preferences = json.loads(config_file.read_text(encoding='utf-8-sig'))['Preferences']
        if (preferences.get('OverrideSaveDataFolder') is not True
                or preferences.get('OverrideSaveStateFolder') is not True):
            raise NotImplementedError('Mesen default/home directory ownership is unknown')
        return preferences['SaveDataFolder'], preferences['SaveStateFolder']
    with config_file.open('rb') as stream:
        config = tomllib.load(stream)
    if config.get('Emu', {}).get('ConsoleType', 0) != 0:
        raise NotImplementedError('DSi NAND needs a format-aware adapter')
    if config.get('Savestate', {}).get('RelocSRAM', False) is not False:
        raise NotImplementedError('melonDS relocated SRAM needs a paired-artifact adapter')
    if any(key.startswith('Instance') and key != 'Instance0' for key in config):
        raise NotImplementedError('melonDS multiplayer save ownership is unknown')
    if (config.get('DLDI', {}).get('Enable', False)
            or config.get('DSi', {}).get('SD', {}).get('Enable', False)):
        raise NotImplementedError('SD/HDD containers need a format-aware adapter')
    return config['Instance0']['SaveFilePath'], config['Instance0']['SavestatePath']


def _save_suffixes(layout, system):
    return layout.get('components', {}).get(system, layout['saves'])


def file_adapter(profile: InstallationProfile, context: LaunchContext,
                 identity: SaveIdentity, config_file, writing, *, members) -> FileSaveAdapter:
    """Resolve one evidenced native component, never scan/copy a shared root.

    ``members`` is the complete set of content members sharing these effective
    roots, not just the selected game. Same-stem aliases are refused on Windows.
    Missing/relative config paths are errors, not RetroBat-default fallbacks.
    """
    layout = LAYOUTS.get(context.emulator)
    if layout is None or context.system not in layout['systems']:
        raise NotImplementedError(
            f'{context.system}/{context.emulator}/{context.core}: '
            'native save/state layout and ownership are unknown')
    profile.require_connected()
    if profile.frontend != 'retrobat':
        raise ValueError('Native RetroBat artifacts require a RetroBat installation')
    if (identity.installation_id != profile.id or identity.runtime != context.emulator
            or identity.core != (context.core or 'none') or identity.core_version != 'none'
            or identity.os != 'windows'):
        raise ValueError('Native artifact identity differs from the selected launch')
    if identity.runtime_version != layout['version']:
        raise NotImplementedError('Native runtime version has no layout evidence')
    expected_core = layout.get('cores', {}).get(
        context.system, 'mgba' if context.emulator == 'mgba' else '')
    if context.core != expected_core:
        raise NotImplementedError('Native core variant has no layout evidence')
    rom = Path(context.rom)
    rom_root = Path(profile.roms)
    if not rom.is_absolute() or not rom_root.is_absolute():
        raise ValueError('Content paths must be native absolute paths')
    relative = rom.relative_to(rom_root).as_posix()
    if relative != identity.member:
        raise ValueError('Native artifact member differs from the selected content')
    if not rom.is_file() or rom.is_symlink():
        raise ValueError('Native artifact content must be an ordinary file')
    if not rom.resolve().is_relative_to(rom_root.resolve()):
        raise ValueError('Native content escapes the selected installation ROM root')
    if rom.suffix.lower() in ('.zip', '.7z', '.gz', '.m3u', '.squashfs', '.bin'):
        raise NotImplementedError('Archive, playlist or NAND content identity is unresolved')
    if rom.suffix.lower() not in CONTENT_SUFFIXES[context.system]:
        raise NotImplementedError('Native content format has no identity evidence')
    owned = tuple(str(portable_member(member)) for member in members)
    if identity.member not in owned:
        raise ValueError('Selected content is absent from the ownership inventory')
    stem = PurePosixPath(identity.member).stem
    if sum(PurePosixPath(member).stem.casefold() == stem.casefold()
           for member in owned) != 1:
        raise ValueError('Ambiguous native save stem; refusing shared storage')
    if identity.format != f'{context.emulator}-{identity.kind}':
        raise ValueError('Native artifact format has no per-game evidence')
    if identity.kind == 'state':
        minimum, maximum, suffix = layout['state']
        if not re.fullmatch(r'0|[1-9][0-9]*', identity.slot):
            raise ValueError('Native state slot must be a canonical ASCII integer')
        if not minimum <= int(identity.slot) <= maximum:
            raise NotImplementedError('Native state slot has no evidence')
        suffix = suffix.format(slot=identity.slot)
    else:
        if context.system not in layout.get('save_systems', layout['systems']):
            raise NotImplementedError('Native save components have incomplete format evidence')
        suffix = _save_suffixes(layout, context.system).get(identity.slot)
        if suffix is None:
            raise NotImplementedError('Native save component needs format/ownership evidence')
    config_file = Path(config_file)
    if (config_file.name != layout['config'] or not config_file.is_absolute()
            or not config_file.resolve().is_relative_to(Path(profile.root).resolve() / 'emulators')):
        raise ValueError('Effective config must belong to the selected installation')
    save_root, state_root = _directories(context.emulator, config_file)
    root = save_root if identity.kind == 'save' else state_root
    if not isinstance(root, str) or not root or not Path(root).is_absolute():
        raise NotImplementedError('Native effective directory is missing or relative')
    root = Path(root)
    if root.exists() and not root.is_dir():
        raise ValueError('Native effective save path is not a directory')
    if any(_is_link(path) for path in (root, *root.parents)):
        raise ValueError('Native effective directory has a storage alias')
    name = str(portable_member(stem + suffix))
    # Distinct stems can collide across components: Game.chr.sav is also the
    # battery of Game.chr.nes. Inventory uniqueness must cover output names.
    suffixes = {value for system in layout['systems']
                for value in _save_suffixes(layout, system).values()}
    minimum, maximum, state_suffix = layout['state']
    suffixes.update(state_suffix.format(slot=slot)
                    for slot in range(minimum, maximum + 1))
    if any((PurePosixPath(member).stem + other).casefold() == name.casefold()
           for member in owned if member != identity.member for other in suffixes):
        raise ValueError('Ambiguous native component filename; refusing shared storage')
    return FileSaveAdapter(identity, root / name, writing, exclusive=True)
