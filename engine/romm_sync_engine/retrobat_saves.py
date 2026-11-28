"""Scoped RetroBat evidence gates using the existing artifact adapters.

Inventory entries are not support claims. Only evidenced, explicitly owned
files can reach FileSaveAdapter; unknown/shared storage has no fallback.
"""
import os
from pathlib import Path, PurePosixPath
import re
import xml.etree.ElementTree as ET

from .installations import Capability
from .retrobat import RetroBatError, _app_path, _config, resolve_path
from .save_adapters import FileSaveAdapter, _is_link, portable_member


# System/core pairs from the pinned 8.3.1 manifest; reasons describe Ludo,
# not absence of native emulator features.
VARIANTS = {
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
    if (context.system, context.core) not in VARIANTS.get(context.emulator, ()):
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


def file_adapter(installation, context, identity, writing, *, exclusive=False, native_name=None):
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
