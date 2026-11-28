"""Opt-in effective-config evidence, not frontend-wide save support.

Read the configuration AFTER RetroBat's generator has run. A template or an
installation inventory root alone cannot establish exclusive game ownership.
"""
import configparser
import io
import os
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET
import zipfile

from . import cemu_saves
from .installations import Capability
from .retrobat import resolve_path
from .retrobat_inventory import select_variant
from .save_adapters import FileSaveAdapter, _is_link, portable_member, require_idle


# Keys come from the cited templates/native source; values always come from the
# selected installation's effective configuration, never from this table.
ROOT_KEYS = {
    'amiberry': ('flat', {
        'states': ('savestate_dir',),
        'nvram': ('nvram_dir',),
        'images': ('saveimage_dir',),
    }),
    'arcadeduck': ('ini', {'states': ('Folders', 'SaveStates')}),
    'ares': ('bml', {'saves': ('Paths', 'Saves')}),
    'azahar': ('qt', {
        'nand': ('Data%20Storage', 'nand_directory'),
        'sdmc': ('Data%20Storage', 'sdmc_directory'),
    }),
    'citra': ('qt', {
        'nand': ('Data%20Storage', 'nand_directory'),
        'sdmc': ('Data%20Storage', 'sdmc_directory'),
    }),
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
