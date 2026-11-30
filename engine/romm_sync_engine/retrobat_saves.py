"""Opt-in effective-config evidence, not frontend-wide save support.

Read the configuration AFTER RetroBat's generator has run. A template or an
installation inventory root alone cannot establish exclusive game ownership.
Runtime artifact selection also requires the effective executable and complete
resolved launch-member inventory; templates are not runtime defaults.
"""
import configparser
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import tempfile
import tomllib
import xml.etree.ElementTree as ET
import zipfile

from . import cemu_saves
from .frontend_installations import checked_path, decode_text
from .installations import Capability, InstallationProfile
from .retrobat import RetroBatError, _app_path, _config, resolve_path
from .retrobat_inventory import select_variant
from .retrobat_launcher import LaunchContext
from .save_adapters import FileSaveAdapter, SaveIdentity, _is_link, portable_member, require_idle


# Keys come from the cited templates/native source; values always come from the
# selected installation's effective configuration, never from this table.
THREEDS_STORAGE_KEYS = {
    'nand': ('Data%20Storage', 'nand_directory'),
    'sdmc': ('Data%20Storage', 'sdmc_directory'),
}
ROOT_KEYS = {
    'amiberry': ('flat', {
        'states': ('savestate_dir',),
        'nvram': ('nvram_dir',),
        'images': ('saveimage_dir',),
    }),
    'arcadeduck': ('ini', {'states': ('Folders', 'SaveStates')}),
    'ares': ('bml', {'saves': ('Paths', 'Saves')}),
    'azahar': ('qt', THREEDS_STORAGE_KEYS),
    'citra': ('qt', THREEDS_STORAGE_KEYS),
    'capriceforever': ('ini', {'states': ('Snapshot', 'SnapshotDirectory')}),
    'blastem': ('braces', {'game': ('ui', 'save_path')}),
    'cemu': ('xml', {'mlc': ('mlc_path',)}),
    'demul': ('ini', {'nvram': ('files', 'nvram')}),
}


def _bml_values(text):
    """Ares' serialized single-line BML subset; no attributes or multiline data."""
    values, nodes = {}, []
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith('//'):
            continue
        depth = len(line) - len(line.lstrip(' \t'))
        match = re.fullmatch(r'([A-Za-z0-9.-]+)(?:: ?(.*))?', line[depth:])
        if not match:
            raise NotImplementedError('Ares BML attributes/multiline values are unsupported')
        while nodes and nodes[-1][0] >= depth:
            nodes.pop()
        if not nodes and depth:
            raise ValueError('Ares BML root cannot be indented')
        name, value = match.groups()
        key = (*[name for _, name in nodes], name)
        if key in values:
            raise ValueError(f'Duplicate Ares BML node: {key}')
        values[key] = value if value is not None else ''
        nodes.append((depth, name))
    return values


def _brace_values(text):
    """BlastEm's line-oriented section grammar, not shell/path expansion."""
    values, sections = {}, []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        if line.endswith('{'):
            name = line[:-1].strip()
            if not name:
                raise ValueError('Unnamed BlastEm config section')
            sections.append(name)
        elif line == '}':
            if not sections:
                raise ValueError('Unexpected BlastEm config section end')
            sections.pop()
        else:
            parts = line.split(None, 1)
            if len(parts) != 2:
                raise ValueError('Missing BlastEm config value')
            key = (*sections, parts[0])
            if key in values:
                raise ValueError(f'Duplicate BlastEm config key: {key}')
            values[key] = parts[1]
    if sections:
        raise ValueError('Unclosed BlastEm config section')
    return values


def _qt_string(value):
    """Decode the path subset of QSettings; refuse other QVariant encodings."""
    if value.startswith('"') and value.endswith('"'):
        value = value[1:-1]
    elif '"' in value or ',' in value:
        raise NotImplementedError('QSettings path is not a single quoted/string value')
    if '"' in value or value.startswith('@'):
        raise NotImplementedError('QSettings typed path values are unknown')
    if '\\' in value.replace('\\\\', ''):
        raise NotImplementedError('QSettings path escape is unsupported')
    return value.replace('\\\\', '\\')


def configured_roots(emulator, values, working_dir, *, windows=False):
    """Resolve explicit values, including launch overrides, without host CWD.

    Keys are tuples of section/key (INI) or element path (XML). Unknown defaults
    and Qt's enabled default flags are refused instead of guessed.
    """
    if emulator not in ROOT_KEYS:
        raise NotImplementedError(f'{emulator}: effective storage mapping is unknown')
    if ROOT_KEYS[emulator][0] == 'qt':
        enabled = values.get(('Data%20Storage', 'use_custom_storage'), 'false').lower()
        default = values.get(('Data%20Storage', 'use_custom_storage\\default'), 'false').lower()
        if enabled not in ('true', '1') or default not in ('false', '0'):
            raise NotImplementedError(f'{emulator}: custom storage is not explicitly enabled')
    roots = {}
    for name, key in ROOT_KEYS[emulator][1].items():
        flag = values.get((*key[:-1], key[-1] + '\\default'), 'false').lower()
        if flag not in ('false', '0'):
            raise NotImplementedError(f'{emulator}: default location for {name} is unknown')
        value = values.get(key, '')
        if not value or any(c in value for c in ('%', '$', '"')) or value.startswith('~'):
            raise NotImplementedError(f'{emulator}: effective location for {name} is unknown')
        roots[name] = resolve_path(value, str(working_dir), windows=windows)
    return roots


def effective_roots(profile, system, emulator, core, config_file, working_dir,
                    *, overrides=None):
    """Read one explicitly selected, installation-owned generated config.

    ``overrides`` carries final launch settings (e.g. Cemu's --mlc), using the
    same keys as configured_roots. The caller must supply the emulator's own
    working directory, not the frontend launcher's directory.
    """
    profile.require_connected()
    if profile.frontend != 'retrobat':
        raise ValueError('Effective RetroBat roots require a RetroBat installation')
    select_variant(system, emulator=emulator, core=core)
    if emulator not in ROOT_KEYS:
        raise NotImplementedError(f'{emulator}: effective storage mapping is unknown')
    root = Path(profile.root).resolve(strict=True)
    config_file = Path(config_file).resolve(strict=True)
    working_dir = Path(working_dir).resolve(strict=True)
    if (root not in config_file.parents
            or not (working_dir == root or root in working_dir.parents)
            or not working_dir.is_dir()):
        raise ValueError('Configuration and working directory must belong to the selected installation')
    parser, keys = ROOT_KEYS[emulator]
    if parser in ('ini', 'qt'):
        config = configparser.ConfigParser(interpolation=None, strict=True)
        config.optionxform = str
        config.read_string(config_file.read_text(encoding='utf-8-sig'))
        values = {(section, key): value
                  for section in config.sections() for key, value in config.items(section)}
        if parser == 'qt':
            relevant = set(keys.values()) | {
                ('Data%20Storage', 'use_custom_storage'),
                ('Data%20Storage', 'use_custom_storage\\default'),
                *(key[:-1] + (key[-1] + '\\default',) for key in keys.values()),
            }
            values = {key: _qt_string(value) for key, value in values.items()
                      if key in relevant}
    elif parser == 'flat':
        config = configparser.ConfigParser(interpolation=None, strict=False)
        config.optionxform = str
        config.read_string('[effective]\n' + config_file.read_text(encoding='utf-8-sig'))
        values = {key: config.get('effective', key[0], fallback='') for key in keys.values()}
    elif parser == 'braces':
        values = _brace_values(config_file.read_text(encoding='utf-8-sig'))
    elif parser == 'bml':
        values = _bml_values(config_file.read_text(encoding='utf-8-sig'))
    else:
        config = ET.parse(config_file).getroot()
        values = {key: (config.findtext('/'.join(key)) or '') for key in keys.values()}
    values.update(overrides or {})
    roots = configured_roots(emulator, values, working_dir, windows=os.name == 'nt')
    for name, value in roots.items():
        path = Path(value)
        if path.exists() and not path.is_dir():
            raise ValueError(f'{emulator}: {name} root is not a directory: {path}')
    return {key: Path(value) for key, value in roots.items()}


def storage_capability(emulator, *, shared=False):
    if shared:
        return Capability('unsupported', 'automated',
                          'Whole cards, HDD, NAND and userdata require a format-aware per-game adapter.')
    return Capability('unknown', 'none',
                      f'{emulator}: roots alone do not prove game naming, slots or format compatibility.')


BLASTEM_SAVE_NAMES = {'sram': 'save.sram', 'i2c': 'save.eeprom', 'nor': 'save.nor'}


def ares_state_file(save_root, game_name, native_system, slot):
    """Ares v146 path override naming; native root name is not a manifest core."""
    if type(slot) is not int or not 1 <= slot <= 9:
        raise ValueError('Ares UI state slots are 1-9')
    root = Path(save_root)
    if not root.is_absolute():
        raise ValueError('Ares save root must be explicitly resolved')
    for name in (game_name, native_system):
        if len(portable_member(name).parts) != 1:
            raise ValueError('Ares requires an exact game basename and native system name')
    prefix = game_name.rsplit('.', 1)[0] if '.' in game_name else game_name
    portable_member(prefix)
    return root / native_system / f'{prefix}.bs{slot}'


def blastem_save_file(save_root, save_type):
    """One verified native save device; lock-on may use a different game root."""
    if save_type not in BLASTEM_SAVE_NAMES:
        raise NotImplementedError('BlastEm save device is absent or unverified')
    if not Path(save_root).is_absolute():
        raise ValueError('BlastEm save root must be explicitly resolved')
    return Path(save_root) / BLASTEM_SAVE_NAMES[save_type]


def blastem_state_file(state_root, native_system, slot, state_format):
    """Source-evidenced naming only; does not establish installed/core support."""
    if native_system not in ('genesis', 'sms'):
        raise NotImplementedError('BlastEm native system/state support is unverified')
    if state_format not in ('native', 'gst'):
        raise ValueError('BlastEm requires an explicit native/gst state format')
    if slot != 'quick' and (type(slot) is not int or not 0 <= slot <= 9):
        raise ValueError('BlastEm slots are 0-9 or quick')
    if not Path(state_root).is_absolute():
        raise ValueError('BlastEm state root must be explicitly resolved')
    extension = 'gst' if native_system == 'genesis' and state_format == 'gst' else 'state'
    name = 'quicksave' if slot == 'quick' else f'slot_{slot}'
    return Path(state_root) / f'{name}.{extension}'


class CemuSaveAdapter(FileSaveAdapter):
    """Versioned envelope around the existing title/account-aware Cemu format.

    Title ID must come from verified game metadata, not a ROM filename guess.
    The selected local account may differ between explicit installations.
    """
    def __init__(self, profile, identity, mlc, title_id, account, writing):
        if (not isinstance(title_id, str)
                or not re.fullmatch(r'0005000[02][0-9a-fA-F]{8}', title_id)
                or int(title_id[8:], 16) == 0):
            raise ValueError('A verified Wii U game/demo title ID is required')
        if type(account) is not int or not 0x80000001 <= account <= 0xffffffff:
            raise ValueError('A selected Cemu persistent account ID is required')
        title_id = title_id.lower()
        if (profile.frontend != 'retrobat' or identity.installation_id != profile.id
                or identity.runtime != 'cemu' or identity.core != 'cemu'
                or identity.kind != 'save' or identity.slot != 'account'
                or identity.format != f'cemu-account-v1:{title_id}'
                or identity.os != 'windows'):
            raise ValueError('Cemu requires exact installation, title format and save identity')
        profile.require_connected()
        self.profile = profile
        self.mlc = Path(mlc)
        if not self.mlc.is_absolute():
            raise ValueError('Cemu MLC must be resolved from effective configuration')
        self.title_id, self.account = title_id, account
        self.unit = cemu_saves.unit(self.mlc, title_id, account)
        super().__init__(identity, self.unit['meta'].parent, writing, exclusive=True)

    def _validate_roots(self):
        self.profile.require_connected()
        require_idle(self.writing)
        for folder in self.unit.values():
            for path in (folder, *folder.parents):
                if _is_link(path):
                    raise ValueError(f'symlink in Cemu save path: {path}')
            for path in folder.rglob('*'):
                if _is_link(path):
                    raise ValueError(f'symlink in Cemu save path: {path}')

    def discover(self):
        self._validate_roots()
        present = any(path.is_file() for name in ('account', 'common')
                      for path in self.unit[name].rglob('*'))
        require_idle(self.writing)
        return self.identity if present else None

    def _payload(self):
        if self.discover() is None:
            raise FileNotFoundError('The selected Cemu title/account has no save data')
        with tempfile.TemporaryDirectory(prefix='ludo-cemu-') as folder:
            destination = Path(folder) / 'save.zip'
            if cemu_saves.pack(self.unit, self.title_id, destination) is None:
                raise FileNotFoundError('The selected Cemu save disappeared during packing')
            self._validate_roots()
            return destination.read_bytes()

    def restore(self, source):
        artifact = self.read(source)
        self.compatibility(artifact)
        self._validate_roots()
        low = self.title_id[8:]
        allowed = (f'{low}/meta', f'{low}/user/common',
                   f'{low}/user/{cemu_saves.PACK_ACCOUNT}')
        with zipfile.ZipFile(io.BytesIO(artifact.payload)) as archive:
            for info in archive.infolist():
                member = str(portable_member(info.filename))
                if not any(member == prefix or member.startswith(prefix + '/')
                           for prefix in allowed):
                    raise ValueError(f'Unowned Cemu save member: {member}')
        with tempfile.TemporaryDirectory(prefix='ludo-cemu-') as folder:
            payload = Path(folder) / 'save.zip'
            payload.write_bytes(artifact.payload)
            cemu_saves.restore(payload, self.mlc, self.title_id, self.account,
                               writing=self.writing)
        return self.path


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


# System/core pairs from the pinned 8.3.1 manifest; reasons describe Ludo,
# not absence of native emulator features.
NATIVE_FILE_VARIANTS = {
    'phoenix': (('3do', ''), ('jaguar', '')),
    'play': (('namco2x6', ''),),
    'ppsspp': (('psp', ''),),
    'project64': (('n64', ''), ('n64dd', '')),
    'psxmame': (('zinc', ''),),
    'raine': (('neogeo', ''), ('neogeocd', '')),
    'redream': (('dreamcast', ''),),
    'rpcs3': (('ps3', ''),),
    'ryujinx': (('switch', ''),),
    'shadps4': (('ps4', ''),),
    'simcoupe': (('samcoupe', 'simcoupe'),),
    'simple64': (('n64', ''),),
    'singe2': (('actionmax', ''), ('daphne', 'singe2'), ('singe', 'singe2')),
    'snes9x': (('snes', ''), ('snes-msu1', '')),
    'ssf': (('saturn', ''),),
    'stella': (('atari2600', ''),),
    'sudachi': (('switch', ''),),
    'supermodel': (('model3', ''),),
    'teknoparrot': (('chihiro', 'chihiro'), ('lindbergh', ''),
                   ('namco2x6', 'pcsx2x6'), ('namco3xx', 'namco3xx'),
                   ('teknoparrot', ''), ('triforce', '')),
}

OPEN_REASONS = {
    'phoenix': 'Phoenix XML does not establish per-game save/state ownership.',
    'play': 'Portable Play data needs game-aware card/container extraction.',
    'ppsspp': 'PSP savedata ownership and frontend state relocation need exact title evidence.',
    'project64': 'Native ROM-header naming and plugin/card ownership remain unverified.',
    'psxmame': 'Driver/set identity and NVRAM/state naming remain unverified.',
    'raine': 'Memory cards and shared-saveram fallback require format-aware title extraction.',
    'redream': 'Shared VMUs require format-aware game extraction; state naming is unverified.',
    'rpcs3': 'Shared dev_hdd0 requires user/title save extraction; state ownership is unverified.',
    'ryujinx': 'NAND containers require account/title-aware extraction; state support is unknown.',
    'shadps4': 'Shared home storage requires user/title-aware extraction; states are unknown.',
    'simcoupe': 'Modified disk ownership and native state support remain unverified.',
    'simple64': 'Native ROM-header naming, codecs and plugin storage remain unverified.',
    'singe2': 'Script-defined persistence has no established per-game save/state contract.',
    'ssf': 'Backup RAM/card ownership needs format-aware extraction; states are unverified.',
    'stella': 'Shared AtariVox/SaveKey EEPROM requires format-aware extraction.',
    'sudachi': 'NAND requires account/title-aware extraction; state support is unknown.',
    'teknoparrot': 'Profile-specific persistence has no established per-game storage contract.',
}

NATIVE_VERSIONS = {
    'snes9x': '1.63',
    'stella': '7.0',
    'supermodel': '0d6fdd2c3b011b668e2148519e6e49acb979d2b7',
    'raine': '0.97.5',
}

# Runtime, kind, native format -> executable-relative directory, slots, suffix.
FILE_RULES = {
    ('snes9x', 'save', 'snes9x-sram'): ('', r'battery', '.srm'),
    ('snes9x', 'state', 'snes9x-state'): ('', r'(?:0|[1-9][0-9]?)', '.{slot:03d}'),
    ('stella', 'state', 'stella-state'): ('state', r'[0-9]', '.st{slot}'),
    ('stella', 'save', 'stella-cty-eeprom'): ('nvram', r'battery', '_eeprom.dat'),
    ('stella', 'save', 'stella-fa2-flash'): ('nvram', r'flash', '_flash.dat'),
    ('supermodel', 'save', 'supermodel-nvram'): ('NVRAM', r'battery', '.nv'),
    ('supermodel', 'state', 'supermodel-state'): ('Saves', r'[0-9]', '.st{slot}'),
    ('raine', 'state', 'raine-state'): ('savegame', r'[0-9]', '.sv{slot}'),
}

NAME_PREFIXES = {('raine', 'neogeocd'): 'ncd_'}


def capability(context, kind):
    if kind not in ('save', 'state'):
        raise ValueError('Expected save or state')
    if (context.system, context.core) not in NATIVE_FILE_VARIANTS.get(context.emulator, ()):
        raise ValueError('Runtime/system/core pair is outside this evidence batch')
    if any(runtime == context.emulator and artifact_kind == kind
           for runtime, artifact_kind, _ in FILE_RULES):
        return Capability('available', 'automated',
                          'Owned native formats only; exact version/name/config evidence required. '
                          'Shared storage and backend runtime integration remain unsupported.')
    return Capability('unknown', 'automated', OPEN_REASONS[context.emulator])


def _unlinked_path(path):
    for part in (path, *path.parents):
        if _is_link(part):
            raise ValueError(f'Linked storage has no exclusive ownership evidence: {part}')


def _snes9x_directory(emulator_dir, kind):
    config_path = emulator_dir / 'snes9x.conf'
    _unlinked_path(config_path)
    text = config_path.read_text(encoding='utf-8')
    if text.startswith('\ufeff'):
        raise NotImplementedError('BOM-prefixed Snes9x config has no effective-section evidence')
    lines = iter(text.splitlines())
    section = ''
    settings = {}
    for line in lines:
        line = line.strip()
        if not line or line.startswith(('#', ';')):
            continue
        if line.startswith('['):
            if not line.endswith(']'):
                raise RetroBatError('Malformed Snes9x section')
            section = line[1:-1].strip()
            continue
        while line.endswith('\\'):
            continuation = next(lines, None)
            if continuation is None:
                raise RetroBatError('Incomplete Snes9x config continuation')
            line = line[:-1] + continuation.strip()
        if '=' not in line:
            raise RetroBatError('Malformed Snes9x setting')
        key, raw = line.split('=', 1)
        # Native ConfigEntry uses ## for a literal #, even inside quotes.
        raw = re.sub(r'##|#.*', lambda match: '#' if match[0] == '##' else '', raw).strip()
        if raw.startswith('"') and raw.endswith('"'):
            raw = raw[1:-1]
        settings[section, key.strip()] = raw
    key = 'Dir:SRAM' if kind == 'save' else 'Dir:Savestates'
    raw = settings.get((r'Settings\Win\Files', key))
    if raw is None:
        raise NotImplementedError(f'Effective Snes9x {key} is unknown')
    if not raw:
        raise NotImplementedError(f'Empty Snes9x {key} needs native fallback evidence')
    return Path(resolve_path(raw, str(emulator_dir), windows=os.name == 'nt'))


def native_file_adapter(installation, context, identity, writing, *, exclusive=False, native_name=None):
    """Resolve one evidenced artifact, not an entire save tree or a RomM mapping.

    Callers bind an exact ROM member/version and exclusive filename ownership.
    Stella needs the effective Cart_Name (including multicart suffix); arcade
    runtimes need the loader-selected game name. Neither is a content-stem guess.
    """
    gate = capability(context, identity.kind)
    if gate.state != 'available':
        raise NotImplementedError(gate.reason)
    if installation.version != '8.3.1':
        raise NotImplementedError('Only RetroBat 8.3.1 has source evidence')
    if not Path(installation.root).is_dir():
        raise FileNotFoundError('Selected RetroBat installation is disconnected')
    if (identity.installation_id != installation.id
            or identity.runtime != context.emulator
            or identity.core != (context.core or context.emulator)
            or identity.os != 'windows'):
        raise ValueError('Save identity does not match the selected Windows runtime')
    version = NATIVE_VERSIONS[context.emulator]
    if identity.runtime_version != version or identity.core_version != version:
        raise ValueError(f'{context.emulator} naming evidence is limited to native version {version}')
    rule = FILE_RULES.get((context.emulator, identity.kind, identity.format))
    if rule is None:
        raise NotImplementedError('Native format has no owned-file evidence; shared storage is refused')
    subdirectory, slots, suffix = rule
    if not re.fullmatch(slots, identity.slot):
        raise ValueError('Slot is outside the evidenced native format')
    member = PurePosixPath(identity.member)
    portable_member(member.name)
    rom = Path(context.rom)
    if not rom.is_absolute() or rom.name != member.name or not rom.is_file():
        raise ValueError('Exact resolved content member is required')
    if context.emulator not in ('supermodel', 'raine') and rom.suffix.lower() in (
            '.zip', '.7z', '.squashfs'):
        raise NotImplementedError('Archive member resolution has no native ownership evidence')
    if exclusive is not True:
        raise ValueError('Shared or colliding names need a format-aware ownership adapter')
    local = Path(installation.root) / 'emulationstation'
    launcher_config = local / 'emulatorLauncher.cfg'
    _unlinked_path(launcher_config)
    emulator_dir = _app_path(_config(launcher_config), local, context.emulator)
    _unlinked_path(emulator_dir)
    if context.emulator == 'snes9x':
        if native_name is not None:
            raise ValueError('Snes9x uses the resolved content stem, not a native-name override')
        name = member.stem
        directory = _snes9x_directory(emulator_dir, identity.kind)
    else:
        if not isinstance(native_name, str) or not native_name:
            raise ValueError('Exact effective native name evidence is required')
        if len(portable_member(native_name).parts) != 1:
            raise ValueError('Native name must be one filename component')
        name = native_name
        directory = emulator_dir / subdirectory
        if context.emulator == 'supermodel':
            games = emulator_dir / 'Config/Games.xml'
            _unlinked_path(games)
            root = ET.parse(games).getroot()
            matches = [game for game in root.findall('game') if game.get('name') == name]
            if root.tag != 'games' or len(matches) != 1:
                raise ValueError('Native game name is not unique in effective Games.xml')
    if directory.exists() and not directory.is_dir():
        raise RetroBatError('Configured native storage is not a directory')
    extension = suffix.format(slot=int(identity.slot)) if identity.kind == 'state' else suffix
    filename = NAME_PREFIXES.get((context.emulator, context.system), '') + name + extension
    portable_member(filename)
    if context.emulator == 'stella' and filename.casefold() in (
            'savekey_eeprom.dat', 'atarivox_eeprom.dat'):
        raise NotImplementedError('Shared peripheral EEPROM requires format-aware extraction')
    path = directory / filename
    _unlinked_path(path)

    def guarded_writing():
        _unlinked_path(path)
        return writing()

    return FileSaveAdapter(identity, path, guarded_writing, exclusive=True)
