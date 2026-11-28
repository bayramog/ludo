"""Read-only standalone storage evidence, not a whole-emulator sync adapter.

The selected launch variant and effective config are explicit inputs. Paths
below are diagnostic storage locations, never proof of per-game ownership.
"""
import configparser
from dataclasses import asdict
from pathlib import Path, PureWindowsPath
import tomllib

from .installations import Capability
from .retrobat import RetroBatInstallation, resolve_path
from .retrobat_launcher import LaunchContext


# (systems, cores, save refusal). Empty cores mean a standalone executable.
# Sources and unresolved runtime/version boundaries live in docs/windows/status.
POLICIES = {
    'tsugaru': (('fmtowns',), ('tsugaru',), None),
    'vita3k': (('psvita',), ('',), None),
    'winuae': (('amiga1200', 'amiga4000', 'amiga500', 'amigacd32', 'amigacdtv'),
               ('', 'cd32', 'cdtv'), None),
    'xemu': (('xbox',), ('',), 'Xbox HDD and EEPROM are shared; a format-aware adapter is required.'),
    'xemu-chihiro': (('chihiro',), ('',),
                     'HDD, EEPROM and QCOW2 snapshot storage require a format-aware adapter.'),
    'xenia': (('xbox360',), ('',), 'Content includes saves, profiles and DLC; bulk sync is refused.'),
    'xenia-canary': (('xbox360',), ('',), 'Content includes saves, profiles and DLC; bulk sync is refused.'),
    'xenia-edge': (('xbox360',), ('',), 'Content includes saves, profiles and DLC; bulk sync is refused.'),
    'xenia-manager': (('xbox360',), ('canary', 'mousehook', 'netplay'),
                      'Each managed runtime needs its own effective config; bulk content sync is refused.'),
    'xm6pro': (('x68000',), ('',), None),
    'xroar': (('coco', 'dragon32'), ('',), None),
    'yabasanshiro': (('saturn',), ('',),
                     'Backup RAM is shared; a format-aware adapter is required.'),
    'ymir': (('saturn',), ('',),
             'Shared internal/cartridge backup RAM is refused; per-game mode needs identity evidence.'),
    'yuzu': (('switch',), ('',),
             'NAND/userdata is shared; title/account extraction is required, not a NAND copy.'),
    'zesarux': (('zxspectrum',), ('',), None),
    'zinc': (('zinc',), ('',), None),
}


# Parser, section, key. No inferred defaults: generated/session configuration
# may differ from the shipped templates, especially for Xenia Manager.
CONFIG_PATHS = {
    'xemu': ('toml', {
        'hdd': ('sys.files', 'hdd_path'),
        'eeprom': ('sys.files', 'eeprom_path'),
    }),
    'xemu-chihiro': ('toml', {
        'hdd': ('sys.files', 'hdd_path'),
        'eeprom': ('sys.files', 'eeprom_path'),
        'snapshot_store': ('chihiro.roms', 'snapshot_store_path'),
    }),
    'xenia': ('toml', {
        'content': ('Storage', 'content_root'),
        'storage': ('Storage', 'storage_root'),
    }),
    'winuae': ('ini', {
        'states': ('WinUAE', 'StatefilePath'),
        'saveimages': ('WinUAE', 'SaveimagePath'),
        'nvram': ('WinUAE', 'NVRAMPath'),
    }),
    'yabasanshiro': ('ini', {
        'states': ('0.9.11', 'General\\SaveStates'),
        'backup_ram': ('0.9.11', 'Memory\\Path'),
    }),
    'ymir': ('toml', {
        'backup_memory': ('General.PathOverrides', 'BackupMemory'),
        'persistent_state': ('General.PathOverrides', 'PersistentState'),
        'states': ('General.PathOverrides', 'SaveStates'),
        'internal_backup_ram': ('System', 'InternalBackupRAMImagePath'),
        'cartridge_backup_ram': ('Cartridge.BackupRAM', 'ImagePath'),
    }),
}
for _runtime in ('xenia-canary', 'xenia-edge', 'xenia-manager'):
    CONFIG_PATHS[_runtime] = CONFIG_PATHS['xenia']


def _configured_path(raw, base, *, windows, default=False):
    if raw is not None and not isinstance(raw, str):
        raise ValueError('Storage path must be a string')
    if raw is None or not raw.strip() or (default and raw == 'default'):
        return None
    return resolve_path(raw, base, windows=windows)


def save_capabilities(installation: RetroBatInstallation, context: LaunchContext) -> dict:
    """F2 installation/launch facts -> F2 capability states, without fallback."""
    if not Path(installation.root).is_dir():
        raise FileNotFoundError(f'Installation is disconnected: {installation.root}')
    if context.emulator not in POLICIES:
        raise NotImplementedError(f'No standalone save evidence for {context.emulator}')
    systems, cores, refusal = POLICIES[context.emulator]
    valid = context.system in systems and context.core in cores
    if context.emulator == 'winuae':
        expected = {'amigacd32': 'cd32', 'amigacdtv': 'cdtv'}.get(context.system, '')
        # The pinned XML has no cores; the issue brief also names cd32/cdtv.
        valid = valid and context.core in ('', expected)
    if not valid:
        raise ValueError('Standalone save variant is absent from the RetroBat 8.3.1 evidence table')
    if installation.version != '8.3.1':
        reason = 'Only RetroBat 8.3.1 inventory was researched; runtime support is unknown.'
        return {kind: asdict(Capability(reason=reason)) for kind in ('saves', 'states')}
    saves = (Capability('unsupported', 'automated', refusal) if refusal else
             Capability(reason='Effective per-game ownership/naming is unproven; no save transfer adapter.'))
    states = Capability(reason='Native state naming, dependencies and version compatibility remain open.')
    if context.emulator == 'xemu-chihiro':
        states = Capability('unsupported', 'automated',
                            'Shared QCOW2 snapshots cannot be treated as per-game state files.')
    return {'saves': asdict(saves), 'states': asdict(states)}


def storage_locations(runtime: str, config_file: str | Path,
                      working_directory: str | Path, *, windows: bool = False) -> dict[str, str | None]:
    """Read explicit paths from an effective config; preserve unresolved keys.

    The caller supplies the emulator's launch CWD, not this process's CWD.
    Blank/default settings stay unresolved instead of choosing another root.
    These locations must not be passed to a generic file/directory save adapter.
    """
    if runtime not in CONFIG_PATHS:
        raise NotImplementedError(f'Effective storage configuration is unproven for {runtime}')
    parser, fields = CONFIG_PATHS[runtime]
    text = Path(config_file).read_text(encoding='utf-8-sig')
    if parser == 'toml':
        values = tomllib.loads(text)

        def read(section, key):
            current = values
            for part in section.split('.'):
                current = current.get(part, {})
                if not isinstance(current, dict):
                    raise ValueError(f'Invalid storage config section: {section}')
            return current.get(key)
    else:
        # Emulator INIs do not inherit Python's special [DEFAULT] section.
        values = configparser.ConfigParser(interpolation=None, default_section='')
        values.read_string(text)

        def read(section, key):
            return values.get(section, key, fallback=None)

    base = resolve_path('.', str(working_directory), windows=windows)
    result = {}
    raw_paths = {}
    for name, (section, key) in fields.items():
        raw = read(section, key)
        raw_paths[name] = raw
        result[name] = _configured_path(
            raw, base, windows=windows,
            default=runtime == 'ymir' and section == 'General.PathOverrides')
    if runtime in ('xenia', 'xenia-canary', 'xenia-edge', 'xenia-manager'):
        raw = raw_paths['content']
        if result['content'] is not None:
            absolute = PureWindowsPath(raw).is_absolute() if windows else Path(raw).is_absolute()
            if not absolute:
                # Mainline/Canary source proves this base. Other forks remain
                # unresolved, rather than inheriting another executable's rule.
                storage = result['storage'] if runtime in ('xenia', 'xenia-canary') else None
                result['content'] = (resolve_path(raw, storage, windows=windows)
                                     if storage else None)
    if runtime == 'ymir':
        per_game = read('System', 'InternalBackupRAMPerGame')
        if per_game is not None and type(per_game) is not bool:
            raise ValueError('InternalBackupRAMPerGame must be a boolean')
        if per_game:
            result['internal_backup_ram'] = None
    return result
