"""Scoped RetroBat evidence gates using the existing artifact adapters.

Inventory entries are not support claims. Only evidenced, explicitly owned
files can reach FileSaveAdapter; unknown/shared storage has no fallback.
"""
import configparser
import os
from pathlib import Path, PurePosixPath
import re

from .installations import Capability
from .retrobat import RetroBatError, resolve_path
from .save_adapters import FileSaveAdapter, portable_member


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
    for version in (identity.runtime_version, identity.core_version):
        if version.casefold() in ('unknown', 'none', 'default'):
            raise ValueError('Exact native version evidence is required')
    member = PurePosixPath(identity.member)
    portable_member(member.name)
    rom = Path(context.rom)
    if not rom.is_absolute() or rom.name != member.name:
        raise ValueError('Exact resolved content member is required')
    if rom.suffix.lower() in ('.zip', '.7z', '.squashfs'):
        raise NotImplementedError('Archive member resolution has no Snes9x evidence')
    if not exclusive:
        raise ValueError('Shared or colliding names need a format-aware ownership adapter')
    emulator_dir = Path(installation.paths['emulators']) / 'snes9x'
    config = configparser.ConfigParser(interpolation=None, delimiters=('=',))
    config.read_string((emulator_dir / 'snes9x.conf').read_text(encoding='utf-8-sig'))
    section = r'Settings\Win\Files'
    key = 'Dir:SRAM' if identity.kind == 'save' else 'Dir:Savestates'
    if not config.has_option(section, key):
        raise NotImplementedError(f'Effective Snes9x {key} is unknown')
    raw = config.get(section, key).strip().strip('"')
    if not raw:
        raise NotImplementedError(f'Empty Snes9x {key} needs native fallback evidence')
    # Snes9x resolves relative settings against the executable directory.
    directory = Path(resolve_path(raw, str(emulator_dir), windows=os.name == 'nt'))
    if directory.exists() and not directory.is_dir():
        raise RetroBatError(f'Snes9x {key} is not a directory')
    if identity.kind == 'save':
        if identity.slot != 'battery' or identity.format != 'snes9x-sram':
            raise ValueError('Expected Snes9x battery SRAM identity')
        extension = '.srm'
    else:
        if identity.format != 'snes9x-state' or not re.fullmatch(r'(?:0|[1-9][0-9]?)', identity.slot):
            raise ValueError('Expected Snes9x numbered state slot 0 through 99')
        extension = f'.{int(identity.slot):03d}'
    return FileSaveAdapter(identity, directory / (member.stem + extension),
                           writing, exclusive=True)
