"""Conservative, explicit RetroBat runtime artifact selection.

The frontend launch contract does not expose emulatorLauncher's generated
runtime configuration. Callers must supply that effective file, executable and
the complete set of resolved launch members; templates are not defaults here.
"""

import configparser
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import tomllib

from .frontend_installations import checked_path, decode_text
from .installations import Capability
from .save_adapters import FileSaveAdapter, _is_link, portable_member


VARIANTS = {
    'desmume': (('nds', None),),
    'dolphin': (('gamecube', None), ('triforce', None), ('wii', None)),
    'dolphin-triforce': (('triforce', None),),
    'dosbox': (('dos', None),),
    'dosbox-pure': (('dos', None),),
    'dosbox-staging': (('dos', None),),
    'duckstation': (('psx', None),),
    'eden': (('switch', None),),
    'eka2l1': (('ngage', None),),
    'exodos': (('exodos', None), ('exowin3x', None), ('exowin9x', None)),
    'fbneo': (('fbneo', 'arcade'),),
    'flycast': (('atomiswave', None), ('dreamcast', None),
                ('naomi2', None), ('naomi', None)),
    'gopher64': (('n64', None),),
    'groovymame': (('mame', None),),
    'gsplus': (('apple2gs', 'gsplus'),),
    'hatari': (('atarist', None),),
    'hbmame': (('hbmame', None),),
    'hypseus': (('actionmax', 'hypseus'), ('daphne', 'hypseus'), ('singe', 'hypseus')),
    'jgenesis': tuple((s, None) for s in (
        'gamegear', 'gb', 'gba', 'gbc', 'mastersystem', 'megacd',
        'megadrive', 'nes', 'sega32x', 'snes')),
}

_UNRESOLVED = {
    'dolphin': 'GCI ownership, raw cards, Wii NAND/SD and native state identity need format-aware evidence.',
    'dolphin-triforce': 'Triforce storage and state layout are not established for the shipped binary.',
    'dosbox': 'Guest mounts and game-owned files are unresolved; never copy a mounted disk or directory.',
    'dosbox-pure': 'Standalone path_saves is not a libretro contract; ZIP/HDD ownership is unresolved.',
    'dosbox-staging': 'Guest mounts and native state availability need versioned evidence.',
    'duckstation': 'Card mode, serial/title/playlist identity and native state version are unresolved.',
    'eden': 'Effective save_directory and account/title ownership are unresolved; never copy NAND.',
    'eka2l1': 'Symbian UID and device/drive ownership are unresolved; never copy device userdata.',
    'exodos': 'Collection shortcuts need per-title guest-emulation and disk/file ownership evidence.',
    'fbneo': 'Driver identity and EEPROM/state version are unresolved; never copy support HDDs.',
    'flycast': 'VMU/arcade NVRAM ownership and native state identity require format-aware evidence.',
    'gopher64': 'Portable and RetroBat mirror synchronization plus native game identity are unresolved.',
    'groovymame': 'Driver/clone identity, effective argv and state support need versioned evidence.',
    'gsplus': 'Writable mounted disk images need game-aware extraction; whole-image copying is refused.',
    'hatari': 'Writable floppy/HDD ownership and generated snapshot paths need versioned evidence.',
    'hbmame': 'Driver/clone identity, effective argv and state support need versioned evidence.',
    'hypseus': 'Daphne NVRAM and Singe script storage are title-specific; native states are unverified.',
}

# jgenesis v0.11.2 uses the loaded extension as its namespace, except Sega CD.
_JGENESIS_EXTENSIONS = {
    'gamegear': ('gg', 'sms'), 'mastersystem': ('sms', 'gg'),
    'gb': ('gb', 'gbc'), 'gbc': ('gbc', 'gb'),
    'gba': ('gba', 'bin'), 'megacd': ('cue', 'chd'),
    'megadrive': ('gen', 'md', 'bin', 'smd'), 'nes': ('nes',),
    'sega32x': ('32x', 'bin'), 'snes': ('sfc', 'smc'),
}
_SINGLE_SAVE_SYSTEMS = {'gamegear', 'mastersystem', 'megadrive', 'nes', 'sega32x'}
_HATARI_SLOTS = {'manual': 'szMemoryCaptureFileName', 'auto': 'szAutoSaveFileName'}


def artifact_capability(system, emulator, core, kind):
    if (system, core) not in VARIANTS.get(emulator, ()):
        raise ValueError('Unknown RetroBat runtime variant')
    if kind not in ('save', 'state'):
        raise ValueError('Invalid artifact kind')
    if emulator == 'hatari' and kind == 'state':
        return Capability('available', 'automated',
                          'Hatari 2.5.0 effective snapshot filenames and complete per-title path ownership required.')
    if emulator == 'gopher64' and kind == 'state':
        return Capability('available', 'automated',
                          'Gopher64 1.1.42 portable native states for direct big-endian Z64 content only; no mirror sync.')
    if emulator in _UNRESOLVED:
        return Capability('unknown', 'automated', _UNRESOLVED[emulator])
    if emulator == 'jgenesis' and kind == 'save' and system not in _SINGLE_SAVE_SYSTEMS:
        return Capability('unsupported', 'automated',
                          'Auxiliary RTC/coprocessor files or Sega CD backup RAM need an owned-set adapter.')
    return Capability('available', 'automated',
                      'Explicit effective config and collision-free resolved members only; no live evidence.')


def _directory(value, relative_to):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('Effective artifact directory is missing')
    windows = PureWindowsPath(value)
    if (windows.drive and not windows.is_absolute()
            or windows.root and not windows.drive and not Path(value).is_absolute()):
        raise ValueError('Ambiguous Windows artifact directory')
    path = checked_path(value)
    path = path if path.is_absolute() else relative_to / path
    _unlinked(path)
    if path.exists() and not path.is_dir():
        raise ValueError('Artifact root is not a directory')
    return path.resolve()


def _ini(path, data):
    config = configparser.ConfigParser(interpolation=None, strict=True)
    config.read_string(decode_text(data, path))
    if config.defaults():
        raise ValueError('INI DEFAULT inheritance is not an emulator configuration feature')
    return config


def _unlinked(path):
    if any(_is_link(parent) for parent in (path, *path.parents)):
        raise ValueError('Linked runtime/artifact path is not supported')


def _snapshot_path(value, working_dir):
    path = checked_path(value)
    portable_member(path.name)
    path = _directory(str(path.parent), working_dir) / path.name
    _unlinked(path)
    if path.suffix.lower() != '.sav' or path.exists() and not path.is_file():
        raise ValueError('Expected a snapshot SAV file, not a disk or directory')
    return path


def _revision(paths):
    stats = (path.stat() for path in paths)
    return tuple((s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_dev, s.st_ino) for s in stats)


def _guarded_adapter(identity, target, writing, executable, config, content, config_bytes,
                     extra_inputs=(), expected_revision=None):
    paths = (executable, config, content, *extra_inputs)
    if target in paths:
        raise ValueError('Artifact destination overlaps runtime inputs')

    initial_revision = _revision(paths) if expected_revision is None else expected_revision

    def guarded_writing():
        for path in (target, *paths):
            _unlinked(path)
        if _revision(paths) != initial_revision or config.read_bytes() != config_bytes:
            raise ValueError('Runtime configuration/content changed; resolve the launch again')
        return writing()

    guarded_writing()
    return FileSaveAdapter(identity, target, guarded_writing, exclusive=True)


def _gopher64_stem(content):
    _unlinked(content)
    if content.suffix.lower() != '.z64' or content.stat().st_size < 0x1000:
        raise NotImplementedError('Only direct big-endian Gopher64 Z64 members are evidenced')
    with content.open('rb') as file:
        header = file.read(64)
        if header[:4] != b'\x80\x37\x12\x40':
            raise NotImplementedError('Gopher64 alternate ROM byte order is unresolved')
        file.seek(0)
        digest = hashlib.file_digest(file, 'sha256').hexdigest().upper()
    game_id = header[0x3B:0x3E].decode('utf-8')
    if '\0' in game_id:
        game_id = 'UNK'
    try:
        name = header[0x20:0x34].decode('utf-8')
    except UnicodeDecodeError:
        name = ''
    name = re.sub(r'[^a-zA-Z0-9_ -]', '', name).strip().replace('\0', '')
    stem = f'{name or game_id}-{digest}'
    portable_member(stem)
    return stem


def artifact_adapter(profile, system, emulator, core, identity, *,
                     executable, effective_config, working_dir, owned_members, writing,
                     owned_state_paths=None):
    """Select one evidenced file using F2 identity and F3's existing adapter.

    No discovery scan, config generation, archive-member guess, cross-OS
    compatibility assertion or whole-card/disk fallback is performed.
    """
    capability = artifact_capability(system, emulator, core, identity.kind)
    if capability.state != 'available':
        raise NotImplementedError(capability.reason)
    if profile.frontend != 'retrobat' or identity.installation_id != profile.id:
        raise ValueError('Artifact must identify the selected RetroBat installation')
    if identity.runtime != emulator or identity.core != (core or emulator) or identity.os != 'windows':
        raise ValueError('Artifact runtime/core/OS differs from the resolved launch')
    profile.require_connected()
    root = Path(profile.root).resolve()
    executable, effective_config = Path(executable), Path(effective_config)
    for path in (executable, effective_config):
        _unlinked(path)
        if (not path.is_absolute() or not path.is_file()
                or not path.resolve().is_relative_to(root) or path.is_symlink()):
            raise ValueError('Executable and effective config must belong to the selected installation')
    application = executable.resolve().parent
    config_bytes = effective_config.read_bytes()
    working_dir = Path(working_dir)
    if not working_dir.is_absolute() or not working_dir.is_dir():
        raise ValueError('Exact runtime working directory is required')
    working_dir = working_dir.resolve()
    members = tuple(owned_members)
    if not members or identity.member not in members or len(set(members)) != len(members):
        raise ValueError('Complete resolved member inventory is required')
    for member in members:
        portable_member(member)
    roms = Path(profile.roms).resolve()
    content = roms.joinpath(*portable_member(identity.member).parts)
    _unlinked(content)
    if not content.is_file() or not content.resolve().is_relative_to(roms):
        raise ValueError('Resolved launch member is missing or outside the installation ROM root')

    if emulator == 'gopher64':
        if identity.runtime_version != '1.1.42':
            raise NotImplementedError('Only Gopher64 1.1.42 native portable state layout has been reviewed')
        if identity.format != 'gopher64-state':
            raise ValueError('Expected Gopher64 native state identity')
        slot = _slot(identity.slot)
        marker = application / 'portable.txt'
        _unlinked(marker)
        if not marker.is_file():
            raise NotImplementedError('Gopher64 nonportable data roots are unresolved')
        if effective_config != application / 'portable_data' / 'config' / 'config.json':
            raise ValueError('Expected the selected portable Gopher64 configuration')
        if not isinstance(json.loads(config_bytes), dict):
            raise ValueError('Gopher64 effective configuration must be a JSON object')
        launch_paths = tuple(roms.joinpath(*portable_member(member).parts) for member in members)
        revision = _revision((executable, effective_config, content, marker, *launch_paths))
        stems = tuple(_gopher64_stem(path) for path in launch_paths)
        stem = stems[members.index(identity.member)]
        if stems.count(stem) != 1:
            raise ValueError('Gopher64 native state identity collides with another launch member')
        directory = _directory(str(application / 'portable_data' / 'data' / 'states'), working_dir)
        return _guarded_adapter(identity, directory / f'{stem}.state{slot}', writing,
                                executable, effective_config, content, config_bytes,
                                extra_inputs=(marker, *launch_paths), expected_revision=revision)

    if emulator == 'hatari':
        if identity.runtime_version != '2.5.0':
            raise NotImplementedError('Only Hatari 2.5.0 snapshot source layout has been reviewed')
        if identity.format != 'hatari-snapshot' or identity.slot not in _HATARI_SLOTS:
            raise ValueError('Expected Hatari manual/auto snapshot identity, not numbered slots')
        config = _ini(effective_config, config_bytes)
        if identity.slot == 'auto' and not config.getboolean('Memory', 'bAutoSave'):
            raise NotImplementedError('Hatari automatic snapshots are disabled')
        configured = {slot: _snapshot_path(config.get('Memory', key), working_dir)
                      for slot, key in _HATARI_SLOTS.items()}
        expected = {(member, slot) for member in members for slot in _HATARI_SLOTS}
        if owned_state_paths is None or set(owned_state_paths) != expected:
            raise ValueError('Complete manual/auto snapshot path ownership inventory is required')
        ownership = {key: _snapshot_path(str(value), working_dir)
                     for key, value in owned_state_paths.items()}
        for slot, path in configured.items():
            if ownership[identity.member, slot] != path:
                raise ValueError('Snapshot ownership differs from effective Hatari configuration')
        if len({str(path).casefold() for path in ownership.values()}) != len(ownership):
            raise ValueError('Snapshot path collides with another title or slot')
        target = configured[identity.slot]
        if target.name.casefold() in ('hatari.sav', 'auto.sav'):
            raise ValueError('Global Hatari snapshot filenames are not per-title storage')
        if any(target == roms.joinpath(*portable_member(member).parts) for member in members):
            raise ValueError('Snapshot destination overlaps launch content')
        return _guarded_adapter(identity, target, writing, executable, effective_config, content,
                                config_bytes)

    if emulator == 'desmume':
        if identity.runtime_version != '0.9.13':
            raise NotImplementedError('Only DeSmuME 0.9.13 source layout has been reviewed')
        if content.suffix.lower() != '.nds':
            raise NotImplementedError('DeSmuME archive/alternate launch member is unresolved')
        config = _ini(effective_config, config_bytes)
        key = 'Battery' if identity.kind == 'save' else 'StateSlots'
        directory = _directory(config.get('PathSettings', key), application)
        namespace = ''
        if identity.kind == 'save':
            if identity.slot != 'battery' or identity.format != 'desmume-dsv':
                raise ValueError('Expected DeSmuME battery DSV identity')
            suffix = '.dsv'
        else:
            if identity.format != 'desmume-state':
                raise ValueError('Expected DeSmuME native state identity')
            suffix = f'.ds{_slot(identity.slot)}'
    else:
        if identity.runtime_version != '0.11.2':
            raise NotImplementedError('Only jgenesis 0.11.2 source layout has been reviewed')
        extension = content.suffix[1:].lower()
        if extension not in _JGENESIS_EXTENSIONS[system]:
            raise NotImplementedError('jgenesis archive/playlist/alternate member is unresolved')
        config = tomllib.loads(config_bytes.decode('utf-8-sig'))['common']
        kind = 'save' if identity.kind == 'save' else 'state'
        mode = config[f'{kind}_path']
        namespace = 'scd' if system == 'megacd' else extension
        if mode == 'RomFolder':
            directory, namespace = content.parent, ''
        elif mode == 'EmulatorFolder':
            directory = application / ('saves' if kind == 'save' else 'states') / namespace
        elif mode == 'Custom':
            directory = _directory(config[f'custom_{kind}_path'], working_dir) / namespace
        else:
            raise NotImplementedError('Unknown jgenesis path mode')
        directory = _directory(str(directory), application)
        if identity.kind == 'save':
            if identity.slot != 'battery' or identity.format != 'jgenesis-sav':
                raise ValueError('Expected jgenesis battery SAV identity')
            suffix = '.sav'
        else:
            if identity.format != 'jgenesis-jst':
                raise ValueError('Expected jgenesis native state identity')
            suffix = f'_{_slot(identity.slot)}.jst'

    # Equal stems collide even across folders; RomFolder confines that check.
    collisions = []
    for member in members:
        candidate = Path(member)
        if candidate.stem.casefold() != content.stem.casefold():
            continue
        if emulator == 'jgenesis':
            if config[f'{kind}_path'] == 'RomFolder':
                if str(candidate.parent).casefold() != str(Path(identity.member).parent).casefold():
                    continue
            elif namespace != ('scd' if system == 'megacd' else candidate.suffix[1:].lower()):
                continue
        collisions.append(member)
    if len(collisions) != 1:
        raise ValueError('Save basename collides with another resolved launch member')
    return _guarded_adapter(identity, directory / (content.stem + suffix), writing,
                            executable, effective_config, content, config_bytes)


def _slot(value):
    if value not in tuple(str(n) for n in range(10)):
        raise ValueError('Native state slot must be 0 through 9')
    return int(value)
