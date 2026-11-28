"""Resolve EmuDeck Windows state without sourcing its PowerShell scripts."""

import os
from pathlib import Path
import re

from .frontend_installations import (
    DiscoveryError, Snapshot, checked_path, decode_text, finish_preview, identity,
    resolve_esde, retroarch_roots,
)

_PATH_KEYS = {
    'emulationpath', 'storagepath', 'romspath', 'savespath', 'biospath',
    'toolspath', 'emuspath', 'esdepath', 'emudeckfolder', 'userfolder',
}
_ASSIGNMENT = re.compile(r'^\s*\$([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$')
_VARIABLE = re.compile(r'\$(?:\{([A-Za-z_][A-Za-z0-9_:]*)\}|([A-Za-z_][A-Za-z0-9_:]*))')


def parse_paths(text, env):
    """Accept only literal path assignments and references to known path values."""
    resolved = {}
    environment = {key.casefold(): value for key, value in env.items()}

    def resolve(key):
        if key in resolved:
            return resolved[key]
        if key in ('home', 'userfolder'):
            return resolve('env:userprofile')
        defaults = {
            'emudeckfolder': '/EmuDeck', 'esdepath': '/EmuDeck/EmulationStation-DE',
            'emuspath': '/EmuDeck/Emulators',
        }
        if key in defaults:
            return resolve('env:appdata') + defaults[key]
        if key in ('env:appdata', 'env:userprofile', 'env:localappdata'):
            value = environment.get(key[4:], '')
            if not value:
                raise DiscoveryError(f"Missing environment path: {key}")
            return value
        raise DiscoveryError(f"Unknown EmuDeck path reference: {key}")

    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        match = _ASSIGNMENT.match(line)
        if not match:
            raise DiscoveryError("Unsupported EmuDeck settings statement")
        key, expression = match[1].lower(), match[2]
        if key in resolved:
            raise DiscoveryError(f"Duplicate EmuDeck path assignment: {key}")
        quoted = re.fullmatch(r"""('(?:[^']|'')*'|"(?:[^"])*")\s*(?:#.*)?""", expression)
        if quoted:
            value = quoted[1][1:-1]
            expand = quoted[1].startswith('"')
            if not expand:
                value = value.replace("''", "'")
        elif _VARIABLE.fullmatch(expression):
            value, expand = expression, True
        elif key not in _PATH_KEYS and re.fullmatch(
                r'(?:\$true|\$false|\$null|[+-]?\d+(?:\.\d+)?)\s*(?:#.*)?',
                expression, re.IGNORECASE):
            continue
        else:
            raise DiscoveryError(f"Unsupported EmuDeck path expression: {key}")
        if expand and ('`' in value or '$' in _VARIABLE.sub('', value)):
            raise DiscoveryError(f"Unsupported EmuDeck path expression: {key}")
        if key not in _PATH_KEYS:
            continue
        if expand:
            value = _VARIABLE.sub(lambda match: resolve((match[1] or match[2]).lower()), value)
        if not value:
            raise DiscoveryError(f"Empty EmuDeck path: {key}")
        resolved[key] = value
    return resolved


def default_settings_path(env, snapshot=None):
    env = {key.upper(): value for key, value in env.items()}
    appdata = env.get('APPDATA')
    home = env.get('USERPROFILE')
    if not appdata or not home:
        raise DiscoveryError("EmuDeck Windows discovery requires APPDATA and USERPROFILE")
    current = checked_path(appdata) / 'EmuDeck' / 'settings.ps1'
    legacy = checked_path(home) / 'EmuDeck' / 'settings.ps1'
    current_exists = snapshot.read(current) is not None if snapshot else current.exists()
    return current if current_exists or not legacy.exists() else legacy


def preview(settings_path=None, standalone_roots=(), previous_revision=None, env=None):
    env = {key.upper(): value for key, value in (os.environ if env is None else env).items()}
    snapshot = Snapshot()
    state = (checked_path(str(settings_path)) if settings_path is not None
             else default_settings_path(env, snapshot))
    state = snapshot.path(state)
    data = snapshot.read(state)
    if data is None:
        raise DiscoveryError(f"EmuDeck settings not found: {state}")
    paths = parse_paths(decode_text(data, state), env)
    for key, value in paths.items():
        if not checked_path(value).is_absolute():
            raise DiscoveryError(f"EmuDeck path must be absolute: {key}")
    # vars.ps1 assigns executable defaults before settings.ps1 overrides any values.
    appdata = env.get('APPDATA')
    if not appdata and ('esdepath' not in paths or 'emuspath' not in paths):
        raise DiscoveryError("Default EmuDeck executable roots require APPDATA")
    manager_root = checked_path(appdata) / 'EmuDeck' if appdata else None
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
    emulators = snapshot.path(emulators)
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
