"""ES-DE 3.1.1 roots and metadata adapter, independent of the hosting shell.

ES-DE media is filename-based, not legacy EmulationStation image XML. This
adapter never executes es_systems commands or changes emulator save ownership.
"""
import hashlib
import json
import ntpath
import os
import posixpath
import re
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PureWindowsPath

from . import paths
from .process_lock import ProcessLock


class EsDeError(ValueError):
    pass


METADATA_FIELDS = frozenset({
    'name', 'desc', 'rating', 'releasedate', 'developer', 'publisher',
    'genre', 'players',
})
MEDIA_TYPES = frozenset({
    'covers', 'screenshots', 'titlescreens', 'miximages', '3dboxes',
    'backcovers', 'fanart', 'marquees', 'physicalmedia', 'videos', 'manuals',
})


def expand_path(value, home, binary, rom=None, cwd=None):
    """Expand only ES-DE variables, never shell/environment substitutions.

    PureWindowsPath inputs allow drive/UNC rules to be tested on other hosts.
    Unqualified relative settings require the frontend's explicit working dir.
    """
    windows = isinstance(home, PureWindowsPath)
    cls = type(home)
    text = value.replace('\\', '/') if windows else value
    if text == '~' or text.startswith('~/'):
        text = str(home) + text[1:]
    for variable, root in (('%ESPATH%', binary), ('%ROMPATH%', rom)):
        if variable in text:
            if root is None:
                raise EsDeError(f'{variable} is not valid here')
            text = text.replace(variable, str(root))
    if re.search(r'%[^%]+%', text) or text.startswith('~'):
        raise EsDeError(f'Unsupported ES-DE path: {value}')
    path = cls(text)
    if windows and path.anchor and not path.is_absolute():
        raise EsDeError(f'Drive-relative or rooted Windows path is ambiguous: {value}')
    if not path.is_absolute():
        if cwd is None:
            raise EsDeError(f'Relative ES-DE setting requires its launch working directory: {value}')
        path = cwd / path
    normalize = ntpath.normpath if windows else posixpath.normpath
    return cls(normalize(str(path)))


def _component(value):
    if not isinstance(value, str):
        raise EsDeError(f'Invalid ES-DE system name: {value!r}')
    try:
        paths._validate_directory_name(value)
    except ValueError as error:
        raise EsDeError(f'Invalid ES-DE system name: {value!r}') from error
    return value


def _xml(path, root_name, fragments=False):
    text = path.read_text(encoding='utf-8-sig')
    if '<!DOCTYPE' in text or '<!ENTITY' in text:
        raise EsDeError(f'DTDs are not supported: {path}')
    if fragments:
        text = re.sub(r'<\?xml.*?\?>', '', text, count=1, flags=re.S)
        text = f'<{root_name}>' + text + f'</{root_name}>'
    try:
        root = ET.fromstring(text, parser=ET.XMLParser(
            target=ET.TreeBuilder(insert_comments=True, insert_pis=True)))
    except ET.ParseError as error:
        raise EsDeError(f'Invalid ES-DE XML in {path}: {error}') from error
    if root.tag != root_name:
        raise EsDeError(f'Expected {root_name} in {path}')
    return root


@dataclass(frozen=True)
class Installation:
    executable: Path
    home: Path
    data: Path
    roms: Path
    media: Path
    bundled_systems: Path
    cwd: Path | None = None

    def systems_paths(self):
        custom = self.data / 'custom_systems' / 'es_systems.xml'
        if custom.is_file():
            yield custom
            if _xml(custom, 'document', fragments=True).find('loadExclusive') is not None:
                return
        if not self.bundled_systems.is_file():
            raise EsDeError(f'ES-DE bundled systems are missing: {self.bundled_systems}')
        yield self.bundled_systems

    def systems(self):
        systems = {}
        for path in self.systems_paths():
            seen = set()
            root = _xml(path, 'document', fragments=True).find('systemList')
            if root is None:
                raise EsDeError(f'Expected systemList in {path}')
            for element in root.findall('system'):
                name = _component((element.findtext('name') or '').strip())
                if name in seen:
                    continue  # ES-DE uses the first definition within each file.
                if (any(not (element.findtext(tag) or '').strip()
                        for tag in ('fullname', 'path', 'extension'))
                        or not element.findall('command')):
                    raise EsDeError(f'Incomplete ES-DE system {name} in {path}')
                seen.add(name)
                systems.setdefault(name, element)
        return systems

    def system_root(self, system):
        _component(system)
        element = self.systems().get(system)
        if element is None:
            raise EsDeError(f'Unknown ES-DE system: {system}')
        value = (element.findtext('path') or '').strip()
        if not value:
            raise EsDeError(f'ES-DE system has no ROM path: {system}')
        return expand_path(value, self.home, self.executable.parent, self.roms, self.cwd)

    def game_path(self, system, game):
        root = self.system_root(system).resolve()
        game = Path(game).resolve()
        try:
            relative = game.relative_to(root)
        except ValueError as error:
            raise EsDeError(f'Game is outside the {system} ROM root: {game}') from error
        if not relative.parts or not game.is_file():
            raise EsDeError(f'Export requires a completed local ROM file: {game}')
        return './' + relative.as_posix()

    def media_path(self, system, game, kind, extension):
        if kind not in MEDIA_TYPES or extension not in ('.png', '.jpg', '.webp', '.mp4', '.pdf'):
            raise EsDeError('Unsupported ES-DE media type or extension')
        relative = Path(self.game_path(system, game)[2:])
        return self.media / system / kind / relative.with_suffix(extension)

    def gamelist(self, system):
        return self.data / 'gamelists' / _component(system) / 'gamelist.xml'

    def gamelist_key(self, system, value):
        """Compare valid absolute/relative entries without rewriting user paths."""
        if not value:
            raise EsDeError('ES-DE game entry has no path')
        root = self.system_root(system).resolve()
        path = Path(value)
        if path.is_absolute() or value.startswith('./'):
            resolved = (root / path).resolve()
            if resolved.is_relative_to(root):
                return './' + resolved.relative_to(root).as_posix()
        return value

    def system_for_game(self, game):
        game = Path(game).resolve()
        matches = []
        for name in self.systems():
            root = self.system_root(name).resolve()
            if game.is_relative_to(root):
                matches.append((len(root.parts), name))
        matches.sort(reverse=True)
        if not matches or (len(matches) > 1 and matches[0][0] == matches[1][0]):
            raise EsDeError('ROM does not belong to a unique configured ES-DE system')
        return matches[0][1]

    def core_for_game(self, system, game, available):
        """Resolve supported RetroArch commands only; never interpret shell XML."""
        element = self.systems()[system]
        label = None
        gamelist = self.gamelist(system)
        if gamelist.is_file():
            root = _xml(gamelist, 'gameList')
            label = root.findtext('alternativeEmulator/label')
            path = self.game_path(system, game)
            for entry in root.findall('game'):
                if self.gamelist_key(system, entry.findtext('path')) == path:
                    label = entry.findtext('altemulator') or label
                    break
        commands = element.findall('command')
        if label:
            commands = [command for command in commands if command.get('label') == label]
        for command in commands:
            match = re.search(r'%CORE_RETROARCH%[/\\]([^\s/\\]+)_libretro\.(?:dll|so|dylib)',
                              command.text or '')
            if match and match[1] in available:
                return match[1]
            if label or command is commands[0]:
                raise EsDeError('ES-DE selected emulator is not an available RetroArch core')
        raise EsDeError('ES-DE has no supported launch command for this game')


def resolve(executable, *, home=None, home_override=None, cwd=None, platform=None):
    executable = Path(executable).resolve()
    if not executable.is_file():
        raise EsDeError(f'ES-DE executable is missing: {executable}')
    binary = executable.parent
    home = Path(home or Path.home()).resolve()
    marker = binary / 'portable.txt'
    if home_override:
        home = Path(home_override).resolve()
    elif marker.is_file():
        lines = marker.read_text(encoding='utf-8-sig').splitlines()
        relative = lines[0] if lines else ''
        if PureWindowsPath(relative).anchor or Path(relative).is_absolute():
            raise EsDeError('portable.txt must contain a path relative to the executable')
        home = (binary / relative.replace('\\', '/')).resolve()
    if not home.is_dir():
        raise EsDeError(f'ES-DE home is missing: {home}')
    data = home / 'ES-DE'
    settings = data / 'settings' / 'es_settings.xml'
    values = {}
    if settings.is_file():
        values = {e.get('name'): e.get('value', '')
                  for e in _xml(settings, 'settings', fragments=True).iter('string')}
    elif (data / 'es_settings.xml').exists():
        raise EsDeError('Legacy ES-DE settings require the frontend migration before integration')
    cwd = Path(cwd).resolve() if cwd else None
    roms = expand_path(values.get('ROMDirectory') or str(home / 'ROMs'), home, binary, cwd=cwd)
    media = expand_path(values.get('MediaDirectory') or str(data / 'downloaded_media'),
                        home, binary, cwd=cwd)
    platform = platform or ('windows' if os.name == 'nt' else 'linux')
    bundled = binary / 'resources' / 'systems' / platform / 'es_systems.xml'
    return Installation(executable, home, data, roms, media, bundled, cwd)


def from_settings(settings):
    executable = settings.get('ES-DE', 'executable', '')
    if not executable:
        return None
    return resolve(executable, home_override=settings.get('ES-DE', 'home', '') or None,
                   cwd=settings.get('ES-DE', 'working_directory', '') or None)


def _read(path):
    if path.is_symlink():
        raise EsDeError(f'Symlink metadata destinations are not supported: {path}')
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return b''


def _atomic(path, data):
    fd, tmp = tempfile.mkstemp(prefix='.ludo-esde-', dir=path.parent)
    try:
        try:
            stream = os.fdopen(fd, 'wb')
        except BaseException:
            os.close(fd)
            raise
        with stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


@dataclass(frozen=True)
class ExportPlan:
    target: Path
    before: tuple[bytes, bytes]
    after: tuple[bytes, bytes]
    conflicts: tuple[str, ...]

    @property
    def token(self):
        return hashlib.sha256(json.dumps(
            [part.hex() for part in self.before + self.after]).encode()).hexdigest()

    @property
    def changed(self):
        return self.before != self.after


def preview(installation, system, source, games):
    """Conservative incremental export; existing user fields are never adopted.

    source is the stable RomM server identity supplied by the managed-export
    caller. Deletions, renames and media downloads belong to that caller.
    """
    if not isinstance(source, str) or not source:
        raise EsDeError('A stable metadata source identity is required')
    target = installation.gamelist(system)
    if target.with_name('.ludo-esde-pending.json').exists():
        raise EsDeError('Interrupted ES-DE export requires rollback before preview')
    ledger_path = target.with_name('.ludo-esde.json')
    before = (_read(target), _read(ledger_path))
    root = _xml(target, 'gameList') if before[0] else ET.Element('gameList')
    ledger = json.loads(before[1]) if before[1] else {'version': 1, 'source': source, 'games': {}}
    if ledger.get('version') != 1 or ledger.get('source') != source:
        raise EsDeError('ES-DE metadata ledger belongs to another source or schema')
    entries = {}
    for entry in root.findall('game'):
        if any(len(entry.findall(field)) > 1 for field in METADATA_FIELDS | {'path'}):
            raise EsDeError('Duplicate ES-DE metadata fields require manual resolution')
        path = installation.gamelist_key(system, entry.findtext('path'))
        if path in entries:
            raise EsDeError(f'Duplicate ES-DE game path: {path}')
        entries[path] = entry
    conflicts, seen = [], set()
    for game in games:
        identity = str(game['id'])
        if identity in seen:
            raise EsDeError(f'Duplicate RomM identity: {identity}')
        seen.add(identity)
        path = installation.game_path(system, game['path'])
        metadata = game['metadata']
        if not isinstance(metadata, dict) or set(metadata) - METADATA_FIELDS:
            raise EsDeError('Only documented descriptive ES-DE metadata fields may be exported')
        if any(not isinstance(value, str) or re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', value)
               for value in metadata.values()):
            raise EsDeError('ES-DE metadata must be valid XML strings')
        if 'rating' in metadata and not 0 <= float(metadata['rating']) <= 1:
            raise EsDeError('ES-DE rating must be between 0 and 1')
        if metadata.get('releasedate'):
            if not re.fullmatch(r'\d{8}T\d{6}', metadata['releasedate']):
                raise EsDeError('ES-DE release dates require YYYYMMDDTHHMMSS')
            datetime.strptime(metadata['releasedate'], '%Y%m%dT%H%M%S')
        old = ledger['games'].get(identity, {'path': path, 'fields': {}})
        if old['path'] != path:
            raise EsDeError(f'RomM game {identity} moved; resolve its rename before exporting')
        if any(key != identity and item['path'] == path for key, item in ledger['games'].items()):
            raise EsDeError(f'ES-DE path already belongs to another RomM game: {path}')
        entry = entries.get(path)
        if entry is None:
            entry = ET.SubElement(root, 'game')
            ET.SubElement(entry, 'path').text = path
            entries[path] = entry
        for field, value in metadata.items():
            node = entry.find(field)
            current = (node.text or '') if node is not None else None
            owned = field in old['fields']
            if (owned and current != old['fields'][field]) or (not owned and node is not None):
                conflicts.append(f'{identity}:{field}')
                continue
            if node is None:
                node = ET.SubElement(entry, field)
            node.text = value
            old['fields'][field] = value
        ledger['games'][identity] = old
    after_xml = ET.tostring(root, encoding='utf-8', xml_declaration=True)
    # Avoid rewriting frontend formatting on an idempotent update.
    if before[0] and ET.tostring(_xml(target, 'gameList')) == ET.tostring(root):
        after_xml = before[0]
    after_ledger = json.dumps(ledger, ensure_ascii=False, sort_keys=True, indent=2).encode('utf-8')
    return ExportPlan(target, before, (after_xml, after_ledger), tuple(conflicts))


def _targets(target):
    return target, target.with_name('.ludo-esde.json')


def _rollback(target, backup_path):
    """Restore the last transaction only if neither file has a foreign edit.

    Also recovers an interrupted write. Backups stay beside the gamelist and
    must travel with a portable installation. No legacy settings are migrated.
    Caller must hold the export lock and ensure ES-DE is closed.
    """
    target = Path(target)
    backup = json.loads(backup_path.read_bytes())
    if backup.get('version') != 1:
        raise EsDeError('Unsupported ES-DE backup version')
    before = tuple(bytes.fromhex(part) for part in backup['before'])
    after = tuple(bytes.fromhex(part) for part in backup['after'])
    files = _targets(target)
    if any(_read(path) not in (old, new) for path, old, new in zip(files, before, after)):
        raise EsDeError('Cannot roll back ES-DE metadata after a frontend edit')
    for path, data in zip(files, before):
        if data:
            _atomic(path, data)
        else:
            path.unlink(missing_ok=True)


def _closed(frontend_closed):
    if frontend_closed is not True:
        raise EsDeError('Close ES-DE before exporting; live gamelist reload is unsafe')
    import psutil
    for process in psutil.process_iter(['name']):
        if (process.info['name'] or '').lower() in ('es-de', 'es-de.exe', 'emulationstation.exe'):
            raise EsDeError('ES-DE is running; close it before editing metadata')


def rollback(target, *, frontend_closed=False):
    _closed(frontend_closed)
    target = Path(target)
    lock = ProcessLock(target.with_name('.ludo-esde.lock'))
    if not lock.acquire():
        raise EsDeError('Another ES-DE export owns this gamelist')
    try:
        pending = target.with_name('.ludo-esde-pending.json')
        _rollback(target, pending if pending.exists() else target.with_name('.ludo-esde-backup.json'))
        pending.unlink(missing_ok=True)
    finally:
        lock.release()


def commit(plan, token, *, frontend_closed=False):
    _closed(frontend_closed)
    if token != plan.token:
        raise EsDeError('ES-DE preview changed; review a fresh preview')
    plan.target.parent.mkdir(parents=True, exist_ok=True)
    lock = ProcessLock(plan.target.with_name('.ludo-esde.lock'))
    if not lock.acquire():
        raise EsDeError('Another ES-DE export owns this gamelist')
    try:
        pending = plan.target.with_name('.ludo-esde-pending.json')
        if pending.exists():
            raise EsDeError('Interrupted ES-DE export requires rollback before writing')
        if tuple(_read(path) for path in _targets(plan.target)) != plan.before:
            raise EsDeError('ES-DE metadata changed after preview')
        if not plan.changed:
            return False
        backup = {'version': 1, 'before': [part.hex() for part in plan.before],
                  'after': [part.hex() for part in plan.after]}
        backup_data = json.dumps(backup).encode()
        _atomic(plan.target.with_name('.ludo-esde-backup.json'), backup_data)
        _atomic(pending, backup_data)
        try:
            for path, data in zip(_targets(plan.target), plan.after):
                _atomic(path, data)
        except OSError:
            _rollback(plan.target, pending)
            pending.unlink()
            raise
        pending.unlink()
        return True
    finally:
        lock.release()
