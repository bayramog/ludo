"""Scoped RetroBat evidence gates using the existing artifact adapters.

Inventory entries are not support claims. Only evidenced, explicitly owned
files can reach FileSaveAdapter; unknown/shared storage has no fallback.
"""
import os
from pathlib import Path, PurePosixPath
import re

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
    'raine': 'Native short-name mapping and save/state directory overrides remain unverified.',
    'redream': 'Shared VMUs require format-aware game extraction; state naming is unverified.',
    'rpcs3': 'Shared dev_hdd0 requires user/title save extraction; state ownership is unverified.',
    'ryujinx': 'NAND containers require account/title-aware extraction; state support is unknown.',
    'shadps4': 'Shared home storage requires user/title-aware extraction; states are unknown.',
    'simcoupe': 'Modified disk ownership and native state support remain unverified.',
    'simple64': 'Native ROM-header naming, codecs and plugin storage remain unverified.',
    'singe2': 'Script-defined persistence has no established per-game save/state contract.',
    'ssf': 'Backup RAM/card ownership needs format-aware extraction; states are unverified.',
    'stella': 'State names use cartridge properties, not ROM filenames; SQLite overrides need resolution.',
    'sudachi': 'NAND requires account/title-aware extraction; state support is unknown.',
    'supermodel': 'Native game short-name and NVRAM/state overrides remain unverified.',
    'teknoparrot': 'Profile-specific persistence has no established per-game storage contract.',
}


def capability(context, kind):
    if kind not in ('save', 'state'):
        raise ValueError('Expected save or state')
    if (context.system, context.core) not in VARIANTS.get(context.emulator, ()):
        raise ValueError('Runtime/system/core pair is outside this evidence batch')
    if context.emulator == 'snes9x':
        return Capability('available', 'automated',
                          'Snes9x exact-file fixtures only; explicit ownership and effective config required.')
    return Capability('unknown', 'automated', OPEN_REASONS[context.emulator])


def _unlinked_path(path):
    for part in (path, *path.parents):
        if _is_link(part):
            raise ValueError(f'Linked storage has no exclusive ownership evidence: {part}')


def _snes9x_directory(emulator_dir, kind):
    config_path = emulator_dir / 'snes9x.conf'
    _unlinked_path(config_path)
    lines = iter(config_path.read_text(encoding='utf-8-sig').splitlines())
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


def file_adapter(installation, context, identity, writing, *, exclusive=False):
    """Resolve one Snes9x artifact, not an entire save tree or a RomM mapping.

    Callers must bind an exact ROM member/version and establish exclusive
    basename ownership. This does not enable the unfinished backend runtime.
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
    if identity.runtime_version != '1.63' or identity.core_version != '1.63':
        raise ValueError('Snes9x naming evidence is limited to native version 1.63')
    member = PurePosixPath(identity.member)
    portable_member(member.name)
    rom = Path(context.rom)
    if not rom.is_absolute() or rom.name != member.name or not rom.is_file():
        raise ValueError('Exact resolved content member is required')
    if rom.suffix.lower() in ('.zip', '.7z', '.squashfs'):
        raise NotImplementedError('Archive member resolution has no Snes9x evidence')
    if exclusive is not True:
        raise ValueError('Shared or colliding names need a format-aware ownership adapter')
    local = Path(installation.root) / 'emulationstation'
    emulator_dir = _app_path(_config(local / 'emulatorLauncher.cfg'), local, context.emulator)
    directory = _snes9x_directory(emulator_dir, identity.kind)
    if directory.exists() and not directory.is_dir():
        raise RetroBatError('Configured Snes9x storage is not a directory')
    if identity.kind == 'save':
        if identity.slot != 'battery' or identity.format != 'snes9x-sram':
            raise ValueError('Expected Snes9x battery SRAM identity')
        extension = '.srm'
    else:
        if identity.format != 'snes9x-state' or not re.fullmatch(r'(?:0|[1-9][0-9]?)', identity.slot):
            raise ValueError('Expected Snes9x numbered state slot 0 through 99')
        extension = f'.{int(identity.slot):03d}'
    filename = member.stem + extension
    portable_member(filename)
    path = directory / filename
    _unlinked_path(path)

    def guarded_writing():
        _unlinked_path(path)
        return writing()

    return FileSaveAdapter(identity, path, guarded_writing, exclusive=True)
