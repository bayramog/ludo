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
from .save_adapters import FileSaveAdapter, SaveIdentity, portable_member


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
}

CONTENT_SUFFIXES = {
    'gb': ('.gb',), 'gba': ('.gba',), 'gbc': ('.gbc', '.gb'), 'sgb': ('.gb',),
    'nds': ('.nds',), 'nes': ('.nes',), 'fds': ('.fds',),
    'snes': ('.sfc', '.smc'), 'mastersystem': ('.sms',),
    'pcengine': ('.pce',), 'supergrafx': ('.pce',), 'pcenginecd': ('.cue',),
}


def _directories(emulator, config_file):
    if emulator == 'mgba':
        parser = configparser.ConfigParser(interpolation=None)
        with config_file.open(encoding='utf-8-sig') as stream:
            parser.read_file(stream)
        section = parser['ports.qt']
        if section.getint('savePlayerId', fallback=0) > 1:
            raise NotImplementedError('mGBA multiplayer save ownership is unknown')
        return section['savegamePath'], section['savestatePath']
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
    expected_core = 'mgba' if context.emulator == 'mgba' else ''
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
        suffix = layout['saves'].get(identity.slot)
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
    name = str(portable_member(stem + suffix))
    return FileSaveAdapter(identity, root / name, writing, exclusive=True)
