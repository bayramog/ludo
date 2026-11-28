"""Read-only setup inventory. A discovered path is not a support claim."""
import hashlib
import os
from pathlib import Path

WINDOWS_DEFAULT_ROOT = 'C:/RetroBat'


def preview_installation(root: str) -> dict:
    path = Path(root).expanduser()
    if not path.is_absolute():
        raise ValueError('Choose an absolute installation folder.')
    path = path.resolve()
    layout = {
        'launcher': path / 'emulatorLauncher.exe',
        'frontend': path / 'emulationstation' / 'emulationstation.exe',
        'roms': path / 'roms',
        'saves': path / 'saves',
        'bios': path / 'bios',
    }
    found = {key: (value.is_file() if key in ('launcher', 'frontend')
                   else value.is_dir()) for key, value in layout.items()}
    missing = [key for key, present in found.items() if not present]
    identity = os.path.normcase(str(path))
    return {
        'id': hashlib.sha256(identity.encode('utf-8')).hexdigest()[:16],
        'name': f'RetroBat: {path.name}',
        'root': str(path),
        'availability': 'missing' if not path.is_dir() else 'partial' if missing else 'available',
        'paths': {key: {'path': str(value), 'exists': found[key]}
                  for key, value in layout.items()},
        'warnings': [f'Not found: {key}' for key in missing],
        'capabilities': {'launch': 'unverified', 'saves': 'unverified',
                         'states': 'unverified', 'metadata': 'unverified'},
        'scope': 'Hardware emulation inventory only. Native games, storefronts, '
                 'source ports and fantasy consoles are excluded.',
        'effect': 'Remember this diagnostic selection in Ludo only. Does not '
                  'activate a launch/sync adapter or change frontend files.',
    }


def installation_setup(roots: list[str], selected: str, windows: bool) -> dict:
    if not isinstance(roots, list) or len(roots) > 32 \
            or any(not isinstance(root, str) or not root.strip() for root in roots):
        raise ValueError('Choose at most 32 non-empty installation folders.')
    candidates = ([selected] if selected else []) + roots
    # Bounded conventional location, not a registry/drive scan. F2-02 owns
    # comprehensive discovery; users can inspect any portable root explicitly.
    if windows and not candidates:
        candidates.append(WINDOWS_DEFAULT_ROOT)
    profiles = {}
    for root in candidates:
        profile = preview_installation(root)
        profiles[profile['id']] = profile
    return {
        'success': True,
        'enabled': windows,
        'profiles': list(profiles.values()),
        'selected_root': selected,
        'notice': 'Read-only previews; save/state support remains unverified. '
                  'Automatic installation resolution and active adapter selection '
                  'require F2-01/F2-02. Existing emulator settings stay unchanged.',
    }
