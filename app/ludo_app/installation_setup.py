"""Read-only setup inventory. A discovered path is not a support claim."""
import hashlib
import json
import os
from dataclasses import asdict
from pathlib import Path

from romm_sync_engine import retrobat
from romm_sync_engine.installations import Capability, InstallationProfile, capabilities


def read_selection(value: str) -> dict:
    if not value:
        return {'root': '', 'identity': ''}
    try:
        selection = json.loads(value)
    except ValueError as exc:
        raise ValueError('Invalid installation selection. Restore a settings backup.') from exc
    if not isinstance(selection, dict) or any(
            not isinstance(selection.get(key), str) for key in ('root', 'identity')):
        raise ValueError('Invalid installation selection. Restore a settings backup.')
    return selection


def preview_installation(root: str, expected_identity: str = '', profile=None) -> dict:
    path = Path(root).expanduser()
    if not path.is_absolute():
        raise ValueError('Choose an absolute installation folder.')
    path = path.resolve()
    identity = os.path.normcase(str(path))
    result = {
        'id': hashlib.sha256(identity.encode('utf-8')).hexdigest()[:16],
        'name': f'RetroBat: {path.name}',
        'root': str(path),
        'identity': '',
        'frontend': 'retrobat', 'installer_owner': 'retrobat', 'runtime': 'unverified',
        'availability': 'missing' if not path.is_dir() else 'partial',
        'paths': {'root': {'path': str(path), 'exists': path.is_dir()}},
        'warnings': [],
        'capabilities': {key: asdict(Capability()) for key in ('launch', 'saves', 'states', 'metadata')},
        'scope': 'Hardware emulation inventory only. Native games, storefronts, '
                 'source ports and fantasy consoles are excluded.',
        'effect': 'Remember this diagnostic selection in Ludo only. Does not '
                  'activate a launch/sync adapter or change frontend files.',
    }
    if profile:
        result.update(id=profile.id, name=profile.name, frontend=profile.frontend,
                      installer_owner=profile.installer_owner, runtime=profile.runtime)
        result['capabilities'].update(capabilities(profile))
        result['paths'].update({
            f'registered_{key}': {'path': getattr(profile, key),
                                 'exists': Path(getattr(profile, key)).is_dir()}
            for key in ('roms', 'saves', 'states', 'metadata')
        })
        if profile.frontend != 'retrobat':
            result['availability'] = 'available' if path.is_dir() else 'missing'
            result['warnings'] = ['Frontend runtime integration is unverified.']
            if result['availability'] == 'available':
                try:
                    result['identity'] = f'{profile.id}-{retrobat.root_identity(path)}'
                    if expected_identity and expected_identity != result['identity']:
                        raise retrobat.RetroBatError(
                            'Selected installation moved or was replaced; explicitly select it again')
                except retrobat.RetroBatError as exc:
                    result['availability'] = 'partial'
                    result['warnings'].append(str(exc))
            return result
    try:
        discovered = retrobat.inspect_installation(path, expected_identity or None)
    except retrobat.RetroBatError as exc:
        result['warnings'] = [str(exc)]
        return result
    result.update(identity=discovered.id, version=discovered.version, availability='available')
    if not profile:
        result['id'] = discovered.id
    result['paths'].update({
        key: {'path': value, 'exists': Path(value).is_file() if key == 'launcher' else Path(value).is_dir()}
        for key, value in {**discovered.paths, 'launcher': discovered.launcher,
                           'home': discovered.home}.items()
    })
    return result


def installation_setup(roots: list[str], selected: dict, windows: bool,
                       registered: list[InstallationProfile], reselect_root: str = '') -> dict:
    if not isinstance(roots, list) or len(roots) > 32 \
            or any(not isinstance(root, str) or not root.strip() for root in roots):
        raise ValueError('Choose at most 32 non-empty installation folders.')
    if not isinstance(reselect_root, str) or (reselect_root and reselect_root not in roots):
        raise ValueError('Explicit reselection requires a chosen installation folder.')
    candidates = ([selected['root']] if selected['root'] else []) + roots
    candidates += [entry.root for entry in registered]
    discovery = retrobat.discover_installations(roots, drives=None if windows else [])
    candidates += [entry['root'] for entry in discovery['installations']]
    candidates += [entry['root'] for entry in discovery['errors']]
    profiles = {}
    selected_path = os.path.normcase(str(Path(selected['root']).expanduser().resolve())) if selected['root'] else ''
    reselected_path = os.path.normcase(str(Path(reselect_root).expanduser().resolve())) if reselect_root else ''
    for root in candidates:
        path = str(Path(root).expanduser().resolve())
        canonical = os.path.normcase(path)
        if canonical in profiles:
            continue
        entry = next((entry for entry in registered
                      if os.path.normcase(str(Path(entry.root).resolve())) == canonical), None)
        expected = selected['identity'] if canonical == selected_path and canonical != reselected_path else ''
        preview = preview_installation(root, expected, entry)
        profiles[canonical] = preview
    return {
        'success': True,
        'enabled': windows,
        'profiles': list(profiles.values()),
        'selected_root': selected['root'],
        'notice': 'Read-only previews; save/state support remains unverified. '
                  'Profiles and paths use the shared installation inventory and resolver. '
                  'Remembering a diagnostic profile leaves active emulator settings unchanged.',
    }
