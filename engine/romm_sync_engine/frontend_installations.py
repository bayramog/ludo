"""Read-only ES-DE snapshots, shared by standalone and manager discovery.

These are installation/configuration facts, not launch or save capabilities.
Nothing here executes a frontend command or changes its configuration.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET


class DiscoveryError(ValueError):
    pass


class Snapshot:
    def __init__(self):
        self.files = {}
        self.executables = {}

    def executable(self, path):
        stat = path.stat()
        current = (stat.st_size, stat.st_mtime_ns, stat.st_ino)
        if path in self.executables and self.executables[path] != current:
            raise DiscoveryError("Executable changed during discovery; preview again")
        self.executables[path] = current

    def read(self, path):
        path = Path(path)
        try:
            data = path.read_bytes()
        except FileNotFoundError:
            data = None
        if data is not None and len(data) > 4 * 1024 * 1024:
            raise DiscoveryError(f"Configuration file too large: {path}")
        if path in self.files and self.files[path] != data:
            raise DiscoveryError("Installation changed during discovery; preview again")
        self.files[path] = data
        return data

    def revision(self):
        digest = hashlib.sha256()
        for path, previous in sorted(self.executables.items(), key=lambda item: str(item[0])):
            stat = path.stat()
            current = (stat.st_size, stat.st_mtime_ns, stat.st_ino)
            if current != previous:
                raise DiscoveryError("Executable changed during discovery; preview again")
            digest.update(json.dumps([str(path), current]).encode('utf-8'))
        for path, data in sorted(self.files.items(), key=lambda item: str(item[0])):
            try:
                current = path.read_bytes()
            except FileNotFoundError:
                current = None
            if current != data:
                raise DiscoveryError("Installation changed during discovery; preview again")
            digest.update(str(path).encode('utf-8'))
            digest.update(b'\0missing\0' if data is None else b'\0present\0' + data)
        return digest.hexdigest()


def identity(path):
    value = str(Path(path).resolve())
    return value.casefold() if os.name == 'nt' else value


def _xml(snapshot, path):
    data = snapshot.read(path)
    if data is None:
        return None
    if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():
        raise DiscoveryError(f"Unsupported XML declaration: {path}")
    try:
        return ET.fromstring(data)
    except ET.ParseError as error:
        raise DiscoveryError(f"Invalid ES-DE XML: {path}") from error


def resolve_esde(root, snapshot):
    """Resolve one Windows portable executable root; never search another profile."""
    root = Path(root).resolve()
    executable = root / 'ES-DE.exe'
    if not executable.is_file():
        raise DiscoveryError(f"ES-DE executable not found: {executable}")
    snapshot.executable(executable)
    marker = snapshot.read(root / 'portable.txt')
    if marker is None:
        raise DiscoveryError("ES-DE portable.txt missing; explicit non-portable home is not supported yet")
    try:
        relative_home = marker.decode('utf-8-sig').strip()
    except UnicodeDecodeError as error:
        raise DiscoveryError("ES-DE portable.txt is not UTF-8") from error
    if Path(relative_home).is_absolute():
        raise DiscoveryError("ES-DE portable.txt must contain a relative home path")
    home = (root / relative_home).resolve()
    candidates = [home / 'ES-DE', home / '.emulationstation']
    # Watch both layouts, including missing files, so migration/reset is visible.
    configs = [(base, _xml(snapshot, base / 'settings' / 'es_settings.xml'))
               for base in candidates]
    present = [(base, xml) for base, xml in configs if xml is not None]
    if len(present) != 1:
        raise DiscoveryError("ES-DE settings missing or ambiguous; finish setup and preview again")
    config, xml = present[0]
    settings = {node.get('name'): node.get('value', '') for node in xml.findall('string')}
    roots = {}
    for name, key in (('ROMDirectory', 'roms'), ('MediaDirectory', 'media')):
        value = settings.get(name, '')
        if value:
            value = value.replace('%ESPATH%', str(root))
            if re.search(r'%[A-Z_]+%', value):
                raise DiscoveryError(f"Unsupported ES-DE path substitution: {name}")
            path = Path(value).expanduser()
            if not path.is_absolute():
                path = root / path
            roots[key] = str(path.resolve())
    if not roots.get('roms'):
        raise DiscoveryError("ES-DE ROMDirectory missing; finish setup and preview again")
    systems = [
        root / 'resources' / 'systems' / 'windows' / 'es_systems.xml',
        config / 'custom_systems' / 'es_systems.xml',
    ]
    cores = {}
    for path in systems:
        definitions = _xml(snapshot, path)
        if definitions is None:
            continue
        for system in definitions.findall('system'):
            name = (system.findtext('name') or '').strip()
            if not name:
                continue
            entries = []
            for command in system.findall('command'):
                match = re.search(r'%CORE_RETROARCH%[/\\]([^/\s\\]+?)_libretro\.(?:dll|so)',
                                  command.text or '')
                if match:
                    entries.append({'label': command.get('label', ''), 'core': match[1]})
            # A custom standalone-only definition must also replace bundled cores.
            cores[name] = entries
    return {
        'id': 'es-de:' + hashlib.sha256(identity(config).encode('utf-8')).hexdigest()[:24],
        'frontend': 'es-de',
        'manager': None,
        'executable': str(executable),
        'config_root': str(config),
        'gamelists_root': str((config / 'gamelists').resolve()),
        'roots': roots,
        'cores': cores,
    }


def retroarch_roots(snapshot, config):
    """Report configured RetroArch roots, without promising save compatibility."""
    data = snapshot.read(config)
    if data is None:
        return None
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError as error:
        raise DiscoveryError(f"RetroArch configuration is not UTF-8: {config}") from error
    keys = {
        'savefile_directory': 'saves', 'savestate_directory': 'states',
        'system_directory': 'bios', 'libretro_directory': 'cores',
    }
    roots = {}
    for line in text.splitlines():
        match = re.fullmatch(r'\s*([a-z_]+)\s*=\s*"([^"]*)"\s*(?:#.*)?', line)
        if not match or match[1] not in keys:
            continue
        value = match[2]
        if not value or value == 'default':
            continue
        path = Path(value).expanduser()
        if not path.is_absolute():
            path = config.parent / path
        roots[keys[match[1]]] = str(path.resolve())
    return roots


def finish_preview(snapshot, installations, previous_revision=None):
    revision = hashlib.sha256(json.dumps(
        {'files': snapshot.revision(), 'installations': installations},
        sort_keys=True, ensure_ascii=True).encode('utf-8')).hexdigest()
    return {
        'installations': installations,
        'revision': revision,
        'changed': previous_revision is not None and previous_revision != revision,
        'read_only': True,
        'requires_confirmation': True,
    }
