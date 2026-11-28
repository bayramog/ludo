"""Resolve EmuDeck Windows state without sourcing its PowerShell scripts."""

import os
from pathlib import Path
import re

from .frontend_installations import (
    DiscoveryError, Snapshot, finish_preview, identity, resolve_esde, retroarch_roots,
)

_PATH_KEYS = {
    'emulationpath', 'storagepath', 'romspath', 'savespath', 'biospath',
    'toolspath', 'emuspath', 'esdepath', 'emudeckfolder', 'userfolder',
}
_ASSIGNMENT = re.compile(r'^\s*\$([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$')
_VARIABLE = re.compile(r'\$(?:\{([A-Za-z_][A-Za-z0-9_:]*)\}|([A-Za-z_][A-Za-z0-9_:]*))')


def parse_paths(text, env):
    """Accept only literal path assignments and references to known path values."""
    values = {}
    for line in text.splitlines():
        match = _ASSIGNMENT.match(line)
        if not match or match[1].lower() not in _PATH_KEYS:
            continue
        key, expression = match[1].lower(), match[2]
        if key in values:
            raise DiscoveryError(f"Duplicate EmuDeck path assignment: {key}")
        quoted = re.fullmatch(r"""('(?:[^']|'')*'|"(?:[^"])*")\s*(?:#.*)?""", expression)
        if quoted:
            value = quoted[1][1:-1]
            expand = quoted[1].startswith('"')
            if not expand:
                value = value.replace("''", "'")
        elif _VARIABLE.fullmatch(expression):
            value, expand = expression, True
        else:
            raise DiscoveryError(f"Unsupported EmuDeck path expression: {key}")
        if '`' in value or (expand and '$(' in value):
            raise DiscoveryError(f"Unsupported EmuDeck path expression: {key}")
        values[key] = (value, expand)

    resolved = {}
    environment = {key.casefold(): value for key, value in env.items()}

    def resolve(key, visiting):
        if key in resolved:
            return resolved[key]
        if key in visiting:
            raise DiscoveryError(f"Cyclic EmuDeck path reference: {key}")
        if key.startswith('env:'):
            if key not in ('env:appdata', 'env:userprofile', 'env:localappdata'):
                raise DiscoveryError(f"Unsupported environment path: {key}")
            result = environment.get(key[4:], '')
            if not result:
                raise DiscoveryError(f"Missing environment path: {key}")
            return result
        if key not in values:
            if key in ('home', 'userfolder'):
                return resolve('env:userprofile', visiting | {key})
            raise DiscoveryError(f"Unknown EmuDeck path reference: {key}")
        value, expand = values[key]
        if expand:
            value = _VARIABLE.sub(lambda match: resolve(
                (match[1] or match[2]).lower(), visiting | {key}), value)
            if '$' in value:
                raise DiscoveryError(f"Unsupported EmuDeck path expression: {key}")
        if not value:
            raise DiscoveryError(f"Empty EmuDeck path: {key}")
        resolved[key] = value
        return value

    for key in values:
        resolve(key, set())
    return resolved


def default_settings_path(env):
    appdata = env.get('APPDATA')
    home = env.get('USERPROFILE')
    if not appdata or not home:
        raise DiscoveryError("EmuDeck Windows discovery requires APPDATA and USERPROFILE")
    current = Path(appdata) / 'EmuDeck' / 'settings.ps1'
    legacy = Path(home) / 'EmuDeck' / 'settings.ps1'
    return current if current.exists() or not legacy.exists() else legacy


def preview(settings_path=None, standalone_roots=(), previous_revision=None, env=None):
    env = os.environ if env is None else env
    state = Path(settings_path) if settings_path else default_settings_path(env)
    state = state.resolve()
    snapshot = Snapshot()
    data = snapshot.read(state)
    if data is None:
        raise DiscoveryError(f"EmuDeck settings not found: {state}")
    try:
        paths = parse_paths(data.decode('utf-8-sig'), env)
    except UnicodeDecodeError as error:
        raise DiscoveryError(f"EmuDeck settings are not UTF-8: {state}") from error
    for key, value in paths.items():
        if not Path(value).is_absolute():
            raise DiscoveryError(f"EmuDeck path must be absolute: {key}")
    # These two defaults are defined in EmuDeck vars.ps1, not storage guesses.
    manager_root = Path(paths['emudeckfolder']) if 'emudeckfolder' in paths else None
    if manager_root is None:
        appdata = env.get('APPDATA')
        if not appdata and ('esdepath' not in paths or 'emuspath' not in paths):
            raise DiscoveryError("Default EmuDeck executable roots require APPDATA")
        manager_root = Path(appdata) / 'EmuDeck' if appdata else None
    esde_root = (Path(paths['esdepath']) if 'esdepath' in paths
                 else manager_root / 'EmulationStation-DE')
    emulators = (Path(paths['emuspath']) if 'emuspath' in paths
                 else manager_root / 'Emulators')
    installation = resolve_esde(esde_root, snapshot)
    installation['manager'] = 'emudeck'
    installation['manager_state'] = str(state)
    installation['manager_roots'] = {
        key: paths[key] for key in
        ('emulationpath', 'storagepath', 'romspath', 'savespath', 'biospath', 'toolspath')
        if key in paths
    }
    installation['emulators_root'] = str(emulators)
    retroarch_config = emulators / 'RetroArch' / 'retroarch.cfg'
    runtime_roots = retroarch_roots(snapshot, retroarch_config)
    installation['retroarch'] = {
        'config': str(retroarch_config),
        'configured': runtime_roots is not None,
        'roots': runtime_roots,
    }
    diagnostics = []
    if runtime_roots is None:
        diagnostics.append("RetroArch configuration missing; runtime roots remain unknown")
    manager_roms = paths.get('romspath')
    if manager_roms and identity(manager_roms) != identity(installation['roots']['roms']):
        diagnostics.append("EmuDeck and ES-DE ROM roots disagree; confirm after manager setup/reset")
    installations = {installation['id']: installation}
    for root in standalone_roots:
        standalone = resolve_esde(root, snapshot)
        installations.setdefault(standalone['id'], standalone)
    result = finish_preview(snapshot, list(installations.values()), previous_revision)
    result['diagnostics'] = diagnostics
    return result
