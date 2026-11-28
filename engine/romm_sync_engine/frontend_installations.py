"""Read-only ES-DE snapshots, shared by standalone and manager discovery.

These are installation/configuration facts, not launch or save capabilities.
Nothing here executes a frontend command or changes its configuration.
"""

import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import xml.etree.ElementTree as ET


class DiscoveryError(ValueError):
    pass


class Snapshot:
    def __init__(self):
        self.files = {}
        self.executables = {}
        self.paths = {}

    def path(self, path):
        path = Path(path)
        try:
            resolved = path.resolve()
        except RuntimeError as error:
            raise DiscoveryError(f"Cannot resolve installation path: {path}") from error
        if path in self.paths and self.paths[path] != resolved:
            raise DiscoveryError("Installation link changed during discovery; preview again")
        self.paths[path] = resolved
        return resolved

    def executable(self, path):
        stat = path.stat()
        current = (stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_dev, stat.st_ino)
        if path in self.executables and self.executables[path] != current:
            raise DiscoveryError("Executable changed during discovery; preview again")
        self.executables[path] = current

    def read(self, path):
        path = Path(path)
        self.path(path)
        data = self._read(path)
        if path in self.files and self.files[path] != data:
            raise DiscoveryError("Installation changed during discovery; preview again")
        self.files[path] = data
        return data

    @staticmethod
    def _read(path):
        try:
            flags = os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_BINARY', 0)
            with os.fdopen(os.open(path, flags), 'rb') as file:
                if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
                    raise DiscoveryError(f"Configuration is not a regular file: {path}")
                data = file.read(4 * 1024 * 1024 + 1)
        except FileNotFoundError:
            return None
        if len(data) > 4 * 1024 * 1024:
            raise DiscoveryError(f"Configuration file too large: {path}")
        return data

    def revision(self):
        digest = hashlib.sha256()
        for path, previous in sorted(self.executables.items(), key=lambda item: str(item[0])):
            stat = path.stat()
            current = (stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_dev, stat.st_ino)
            if current != previous:
                raise DiscoveryError("Executable changed during discovery; preview again")
            digest.update(json.dumps([str(path), current]).encode('utf-8'))
        for path, data in sorted(self.files.items(), key=lambda item: str(item[0])):
            current = self._read(path)
            if current != data:
                raise DiscoveryError("Installation changed during discovery; preview again")
            digest.update(str(path).encode('utf-8'))
            digest.update(b'\0missing\0' if data is None else b'\0present\0' + data)
        for path, resolved in self.paths.items():
            if path.resolve() != resolved:
                raise DiscoveryError("Installation link changed during discovery; preview again")
        return digest.hexdigest()


def identity(path):
    value = str(Path(path).resolve())
    return value.casefold() if os.name == 'nt' else value


def checked_path(value):
    """Reject Windows device/drive-relative paths before filesystem access."""
    if not isinstance(value, str) or not value or any(ord(char) < 32 for char in value):
        raise DiscoveryError("Invalid installation path")
    try:
        value.encode('utf-8')
    except UnicodeEncodeError as error:
        raise DiscoveryError("Installation path contains invalid Unicode") from error
    windows = PureWindowsPath(value)
    if (windows.drive and not windows.root
            or value.startswith('\\') and not windows.drive
            or value.startswith('\\\\.\\')
            or value.startswith('\\\\?\\') and not (
                re.match(r'^\\\\\?\\[A-Za-z]:\\', value)
                or value.upper().startswith('\\\\?\\UNC\\'))):
        raise DiscoveryError("Unsupported Windows device or relative-drive path")
    for part in windows.parts[1:] if windows.anchor else windows.parts:
        if part in ('.', '..'):
            continue
        if (part.endswith(('.', ' ')) or re.search(r'[<>:"|?*]', part)
                or re.fullmatch(r'(?i)(CON|PRN|AUX|NUL|COM[1-9\u00b9\u00b2\u00b3]|LPT[1-9\u00b9\u00b2\u00b3])',
                                part.split('.')[0])):
            raise DiscoveryError("Unsupported Windows filename in installation path")
    if os.name != 'nt' and windows.drive:
        raise DiscoveryError("Windows drive/UNC discovery requires a Windows filesystem")
    return Path(value.replace('\\', '/') if os.name != 'nt' else value)


def decode_text(data, path):
    try:
        return data.decode('utf-16' if data.startswith((b'\xff\xfe', b'\xfe\xff'))
                           else 'utf-8-sig')
    except UnicodeDecodeError as error:
        raise DiscoveryError(f"Configuration is not UTF-8 or BOM-marked UTF-16: {path}") from error


def _xml(snapshot, path):
    data = snapshot.read(path)
    if data is None:
        return None
    text = decode_text(data, path)
    if '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper():
        raise DiscoveryError(f"Unsupported XML declaration: {path}")
    try:
        # ES-DE serializes settings and loadExclusive as XML fragments.
        text = re.sub(r'^\s*<\?xml\b[^?]*\?>', '', text, count=1)
        document = ET.fromstring('<document>' + text + '</document>')
        if not len(document):
            raise DiscoveryError(f"Empty ES-DE XML: {path}")
        return document
    except ET.ParseError as error:
        raise DiscoveryError(f"Invalid ES-DE XML: {path}") from error


def resolve_esde(root, snapshot):
    """Resolve one Windows portable executable root; never search another profile."""
    root = snapshot.path(checked_path(str(root)))
    executable = root / 'ES-DE.exe'
    if not executable.is_file():
        raise DiscoveryError(f"ES-DE executable not found: {executable}")
    snapshot.executable(executable)
    marker = snapshot.read(root / 'portable.txt')
    if marker is None:
        raise DiscoveryError("ES-DE portable.txt missing; explicit non-portable home is not supported yet")
    try:
        lines = marker.decode('utf-8').splitlines()
    except UnicodeDecodeError as error:
        raise DiscoveryError("ES-DE portable.txt must be UTF-8 without a BOM") from error
    relative_home = lines[0] if lines else ''
    if relative_home.startswith('\ufeff'):
        raise DiscoveryError("ES-DE portable.txt must be UTF-8 without a BOM")
    relative_path = checked_path(relative_home) if relative_home else Path('.')
    if relative_path.is_absolute():
        raise DiscoveryError("ES-DE portable.txt must contain a relative home path")
    home = snapshot.path(root / relative_path)
    candidates = [home / 'ES-DE', home / '.emulationstation']
    # Watch both layouts, including missing files, so migration/reset is visible.
    configs = [(base, _xml(snapshot, base / relative))
               for base in candidates
               for relative in ('settings/es_settings.xml', 'es_settings.xml')]
    present = [(base, xml) for base, xml in configs if xml is not None]
    if len(present) != 1:
        raise DiscoveryError("ES-DE settings missing or ambiguous; finish setup and preview again")
    config, xml = present[0]
    if any(node.tag not in ('settings', 'string', 'bool', 'int', 'float') for node in xml):
        raise DiscoveryError("Invalid ES-DE settings structure")
    settings = {node.get('name'): node.get('value', '')
                for node in [*xml.findall('settings/string'), *xml.findall('string')]}
    roots = {}
    for name, key in (('ROMDirectory', 'roms'), ('MediaDirectory', 'media')):
        value = settings.get(name, '')
        if value:
            value = value.replace('~', str(home)).replace('%ESPATH%', str(root))
        else:
            value = str(home / 'ROMs' if key == 'roms' else config / 'downloaded_media')
        path = checked_path(value)
        if not path.is_absolute():
            raise DiscoveryError(f"Relative ES-DE {name} depends on launch working directory")
        roots[key] = str(snapshot.path(path))
    systems = [
        config / 'custom_systems' / 'es_systems.xml',
        config / 'resources' / 'systems' / 'windows' / 'es_systems.xml',
        root / 'resources' / 'systems' / 'windows' / 'es_systems.xml',
    ]
    cores = {}
    for path in systems:
        definitions = _xml(snapshot, path)
        if definitions is None:
            continue
        system_list = definitions.find('systemList')
        if system_list is None:
            raise DiscoveryError(f"ES-DE systemList missing: {path}")
        for system in system_list.findall('system'):
            name = (system.findtext('name') or '').strip()
            if not name or name in cores:
                continue
            entries = []
            for command in system.findall('command'):
                match = re.search(r'%CORE_RETROARCH%[/\\]([^/\s\\]+?)_libretro\.(?:dll|so)',
                                  command.text or '')
                if match:
                    entries.append({'label': command.get('label', ''), 'core': match[1]})
            cores[name] = entries
        if definitions.find('loadExclusive') is not None:
            break
        if path != systems[0]:
            break
    return {
        'id': 'es-de:' + hashlib.sha256(identity(home / 'ES-DE').encode('utf-8')).hexdigest()[:24],
        'frontend': 'es-de',
        'manager': None,
        'executable': str(executable),
        'config_root': str(config),
        'gamelists_root': str(snapshot.path(config / 'gamelists')),
        'roots': roots,
        'cores': cores,
    }


def retroarch_roots(snapshot, config):
    """Report configured RetroArch roots, without promising save compatibility."""
    data = snapshot.read(config)
    if data is None:
        return None
    text = decode_text(data, config)
    keys = {
        'savefile_directory': 'saves', 'savestate_directory': 'states',
        'system_directory': 'bios', 'libretro_directory': 'cores',
    }
    roots = {}
    for line in text.splitlines():
        if re.match(r'\s*#include\b', line):
            raise DiscoveryError(f"RetroArch config includes require explicit resolution: {config}")
        match = re.fullmatch(r'\s*([a-z_]+)\s*=\s*"([^"]*)"\s*(?:#.*)?', line)
        if not match:
            if re.match(r'\s*(?:' + '|'.join(keys) + r')\s*=', line):
                raise DiscoveryError(f"Invalid RetroArch directory setting: {config}")
            continue
        if match[1] not in keys:
            continue
        value = match[2]
        if not value or value == 'default':
            roots.pop(keys[match[1]], None)
            continue
        path = checked_path(str(Path(value).expanduser()))
        if not path.is_absolute():
            path = config.parent / path
        roots[keys[match[1]]] = str(snapshot.path(path))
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
