"""Explicit, conservative RetroBat gamelist export; no discovery or launching."""
import base64
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
import math
import os
from pathlib import Path, PureWindowsPath
import tempfile
import uuid
import xml.etree.ElementTree as ET

from PIL import Image
import psutil

from .paths import canonical_fs_path
from .process_lock import ProcessLock


class ExportConflict(RuntimeError):
    """The frontend or another exporter changed the reviewed state."""


@dataclass
class RetroBatGame:
    rom_id: int
    launch_path: Path
    metadata: dict
    media: dict[str, bytes] = field(default_factory=dict)


def _names(values):
    return ", ".join(str(v.get("name") or v.get("slug") or "")
                     if isinstance(v, dict) else str(v) for v in values if v)


def _xml_text(value):
    if any(not (c in "\t\n\r" or 0x20 <= ord(c) <= 0xD7FF or
                0xE000 <= ord(c) <= 0xFFFD or 0x10000 <= ord(c) <= 0x10FFFF)
           for c in value):
        raise ValueError("Text contains a character forbidden in XML 1.0")
    return value.replace("\r\n", "\n").replace("\r", "\n")


def metadata_fields(rom):
    """Only scraper fields RetroBat understands; never RomM user/play state."""
    meta = rom.get("metadatum") or rom.get("igdb_metadata") or {}
    if not isinstance(meta, dict):
        raise ValueError("Invalid RomM metadata object")
    result = {"name": rom.get("name"), "desc": rom.get("summary") or meta.get("summary")}
    for source, target in (("genres", "genre"), ("developers", "developer"),
                           ("publishers", "publisher")):
        values = rom.get(source) or meta.get(source)
        if values:
            result[target] = _names(values)
    released = rom.get("first_release_date")
    if released is None:
        released = meta.get("first_release_date")
    if released is not None:
        if isinstance(released, (int, float)):
            date = datetime.fromtimestamp(released, timezone.utc)
        else:
            date = datetime.fromisoformat(str(released).replace("Z", "+00:00"))
        result["releasedate"] = date.strftime("%Y%m%dT000000")
    rating = meta.get("total_rating")
    if rating is None:
        rating = rom.get("total_rating")
    if rating is not None:
        rating = float(rating)
        if not math.isfinite(rating) or not 0 <= rating <= 100:
            raise ValueError("RomM total_rating must be between 0 and 100")
        result["rating"] = format(rating / 100, ".6f")
    players = meta.get("player_count")
    if players is not None:
        result["players"] = str(players).strip()
    result = {key: str(value) for key, value in result.items() if value is not None}
    return {key: _xml_text(value) for key, value in result.items()}


def _windows_path(path):
    value = str(path).replace("\\", "/")
    if value.casefold().startswith("//?/unc/"):
        value = "//" + value[8:]
    elif value.startswith("//?/"):
        value = value[4:]
    return PureWindowsPath(value)


def relative_rom_path(root, path):
    """Windows lexical contract is also testable on a non-Windows host."""
    if isinstance(root, PureWindowsPath) and not isinstance(root, Path):
        root, path = _windows_path(root), _windows_path(path)
    else:
        root, path = canonical_fs_path(root), canonical_fs_path(path)
        if os.name == "nt":
            root, path = _windows_path(root), _windows_path(path)
    relative = path.relative_to(root)
    if not relative.parts or any(p in (".", "..") for p in relative.parts):
        raise ValueError("ROM entry point must be inside the effective system path")
    for part in relative.parts:
        stem = part.split(".", 1)[0].rstrip(" ").casefold()
        if (part.endswith((" ", ".")) or any(c in '<>:"|?*' or ord(c) < 32 for c in part)
                or stem in ("con", "prn", "aux", "nul", "conin$", "conout$")
                or (stem[:3] in ("com", "lpt") and stem[3:] in "123456789\u00b9\u00b2\u00b3"
                    and len(stem) == 4)):
            raise ValueError("ROM entry point contains a Windows-reserved filename")
    return _xml_text("./" + relative.as_posix())


def frontend_running():
    for process in psutil.process_iter():
        try:
            # psutil caches Windows process names even after exit.
            if process.is_running() and process.name().casefold() in (
                    "emulationstation.exe", "emulationstation"):
                return True
        except psutil.NoSuchProcess:
            continue
    return False


def _read(path):
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _atomic(path, data):
    fd, name = tempfile.mkstemp(prefix=".ludo-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")


def _encode(data):
    return None if data is None else base64.b64encode(data).decode("ascii")


def _decode(data):
    return None if data is None else base64.b64decode(data, validate=True)


class RetroBatExporter:
    """The caller supplies #12's effective system path, not a guessed root.

    Missing rows are deliberately retained. This is an incremental export, not
    an authoritative library deletion or a reverse scraper sync.
    """
    def __init__(self, system_path, source):
        self.root = Path(system_path)
        if not self.root.is_absolute() or not self.root.is_dir():
            raise ValueError("Effective RetroBat system path is missing or not absolute")
        self.root = self.root.resolve()
        if not source:
            raise ValueError("Stable RomM source identity is required")
        self.source = hashlib.sha256(source.encode("utf-8")).hexdigest()[:20]
        self.state = self.root / ".ludo-retrobat"
        self.gamelist = self.root / "gamelist.xml"
        self.ledger = self.state / "ledger.json"
        self.pending = self.state / "pending.json"

    def _plan(self, games):
        if self.pending.exists():
            raise ExportConflict("Incomplete export: recover it before exporting")
        old_xml, old_ledger = _read(self.gamelist), _read(self.ledger)
        if old_xml is None:
            tree = ET.Element("gameList")
        else:
            parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True, insert_pis=True))
            tree = ET.fromstring(old_xml, parser=parser)
            if tree.tag != "gameList":
                raise ValueError("Not a RetroBat gameList")
        ledger = json.loads(old_ledger) if old_ledger is not None else {
            "version": 1, "entries": {}}
        if not isinstance(ledger, dict) or ledger.get("version") != 1:
            raise ValueError("Unsupported RetroBat ledger version")
        entries = ledger.get("entries")
        if not isinstance(entries, dict):
            raise ValueError("Invalid RetroBat ledger entries")
        for entry in entries.values():
            if (not isinstance(entry, dict) or not isinstance(entry.get("path"), str)
                    or not isinstance(entry.get("fields"), dict)
                    or not isinstance(entry.get("protected", []), list)):
                raise ValueError("Invalid RetroBat managed entry")
        by_path = {}
        for node in tree.findall("game"):
            path = node.findtext("path")
            if path:
                key = self._path_key(path)
                if key in by_path:
                    raise ExportConflict(f"Duplicate frontend path: {path}")
                by_path[key] = node
        changes, preserved, media_files, media_state = [], [], {}, {}
        seen_ids, seen_paths = set(), set()
        for game in games:
            if type(game.rom_id) is not int or game.rom_id <= 0:
                raise ValueError("Positive stable RomM ROM ID required")
            identity = f"{self.source}:{game.rom_id}"
            relative = relative_rom_path(self.root, game.launch_path)
            if not Path(game.launch_path).is_file():
                raise ValueError(f"Choose one existing launch file/playlist: {relative}")
            key = self._path_key(relative)
            if identity in seen_ids or key in seen_paths:
                raise ExportConflict("Duplicate RomM ID or launch path in export")
            seen_ids.add(identity)
            seen_paths.add(key)
            previous = entries.get(identity, {})
            for owner, entry in entries.items():
                if owner != identity and self._path_key(entry["path"]) == key:
                    raise ExportConflict(f"Launch path belongs to another RomM identity: {relative}")
            old_path = previous.get("path")
            node = by_path.get(self._path_key(old_path)) if old_path else None
            if node is not None and key != self._path_key(old_path):
                if key in by_path:
                    raise ExportConflict(f"Rename collides with existing entry: {relative}")
                by_path.pop(self._path_key(old_path))
                node.find("path").text = relative
                by_path[key] = node
                changes.append({"rom_id": game.rom_id, "field": "path", "value": relative})
            if node is None:
                if previous:
                    raise ExportConflict(f"Managed entry was moved/deleted by frontend: {old_path}")
                node = by_path.get(key)
            new_entry = node is None
            if new_entry:
                node = ET.SubElement(tree, "game")
                ET.SubElement(node, "path").text = relative
                by_path[key] = node
                changes.append({"rom_id": game.rom_id, "field": "path", "value": relative})
            desired = metadata_fields(game.metadata)
            desired_media = {}
            for media_field, data in game.media.items():
                if media_field not in ("image", "thumbnail", "marquee"):
                    raise ValueError(f"Unsupported RetroBat media field: {media_field}")
                try:
                    with Image.open(BytesIO(data)) as image:
                        image.verify()
                        extension = {"PNG": "png", "JPEG": "jpg"}.get(image.format)
                    with Image.open(BytesIO(data)) as image:
                        image.load()
                except Image.DecompressionBombError as error:
                    raise ValueError("RetroBat media exceeds the safe image size") from error
                if extension is None:
                    raise ValueError("RetroBat media must be a complete PNG or JPEG")
                digest = hashlib.sha256(data).hexdigest()
                name = f"{self.source}-{game.rom_id}-{media_field}-{digest}.{extension}"
                desired[media_field] = f"./.ludo-retrobat/media/{name}"
                desired_media[media_field] = (name, data)
            managed = dict(previous.get("fields", {}))
            protected = set(previous.get("protected", []))
            for tag, value in desired.items():
                elements = node.findall(tag)
                current = elements[0].text or "" if len(elements) == 1 else None
                owned = tag in managed and current == managed[tag]
                modified_media = False
                if owned and tag in ("image", "thumbnail", "marquee"):
                    managed_path = managed[tag]
                    name = managed_path.removeprefix("./.ludo-retrobat/media/")
                    prefix = f"{self.source}-{game.rom_id}-{tag}-"
                    digest, separator, extension = name.removeprefix(prefix).rpartition(".")
                    if (managed_path != f"./.ludo-retrobat/media/{name}" or
                            not name.startswith(prefix) or not separator or
                            extension not in ("png", "jpg") or len(digest) != 64 or
                            any(c not in "0123456789abcdef" for c in digest)):
                        raise ValueError("Invalid managed media path")
                    existing = _read(self.state / "media" / name)
                    media_state[name] = None if existing is None else hashlib.sha256(existing).hexdigest()
                    modified_media = media_state[name] != digest
                if (tag in protected or len(elements) > 1 or (elements and not owned)
                        or (tag in managed and not elements) or modified_media):
                    preserved.append({"rom_id": game.rom_id, "field": tag})
                    managed.pop(tag, None)
                    protected.add(tag)
                    continue
                if current != value:
                    element = elements[0] if elements else ET.SubElement(node, tag)
                    element.text = value
                    changes.append({"rom_id": game.rom_id, "field": tag, "value": value})
                managed[tag] = value
                if tag in desired_media:
                    name, data = desired_media[tag]
                    existing = _read(self.state / "media" / name)
                    if existing is not None and existing != data:
                        raise ExportConflict(f"User-modified managed media: {name}")
                    media_state[name] = None if existing is None else hashlib.sha256(existing).hexdigest()
                    media_files[name] = data
            entries[identity] = {"path": relative, "fields": managed,
                                 "protected": sorted(protected)}
        new_xml = (ET.tostring(tree, encoding="utf-8", xml_declaration=True)
                   if changes else old_xml)
        new_ledger = _json(ledger)
        if old_ledger is not None and json.loads(old_ledger) == ledger:
            new_ledger = old_ledger
        token = hashlib.sha256(_json([_encode(old_xml), _encode(old_ledger),
                                     _encode(new_xml), _encode(new_ledger),
                                     {k: hashlib.sha256(v).hexdigest()
                                      for k, v in media_files.items()}, media_state])).hexdigest()
        return {"token": token, "changes": changes, "preserved": preserved,
                "old": [old_xml, old_ledger], "new": [new_xml, new_ledger],
                "media": media_files}

    def _path_key(self, path):
        normalized = path.replace("\\", "/")
        if normalized.startswith("~/"):
            return relative_rom_path(self.root, Path(normalized).expanduser()).lower()
        if normalized.startswith("/") and os.name != "nt":
            return relative_rom_path(self.root, Path(normalized)).lower()
        if PureWindowsPath(normalized).is_absolute():
            return relative_rom_path(_windows_path(self.root), normalized).lower()
        if PureWindowsPath(normalized).drive or PureWindowsPath(normalized).root:
            raise ValueError(f"Ambiguous frontend path: {path}")
        parts = normalized.removeprefix("./").split("/")
        if any(part in ("", ".", "..") for part in parts):
            raise ValueError(f"Unsafe frontend path: {path}")
        return "./" + "/".join(parts).lower()

    def preview(self, games):
        plan = self._plan(games)
        return {key: plan[key] for key in ("token", "changes", "preserved")}

    def _lock(self):
        self.state.mkdir(exist_ok=True)
        lock = ProcessLock(self.state / "export.lock")
        if not lock.acquire():
            raise ExportConflict("Another export owns this system")
        return lock

    def _require_closed(self):
        if frontend_running():
            raise ExportConflict("Close RetroBat/EmulationStation before writing or recovering")

    def apply(self, games, token):
        self._require_closed()
        lock = self._lock()
        try:
            plan = self._plan(games)
            if plan["token"] != token:
                raise ExportConflict("Export changed since preview; preview again")
            media_dir = self.state / "media"
            media_dir.mkdir(exist_ok=True)
            for name, data in plan["media"].items():
                path = media_dir / name
                existing = _read(path)
                if existing is not None and existing != data:
                    raise ExportConflict(f"User-modified managed media: {name}")
                if existing is None:
                    _atomic(path, data)
            if plan["old"] == plan["new"]:
                return {"changed": False, "backup": None}
            self._require_closed()
            if [_read(self.gamelist), _read(self.ledger)] != plan["old"]:
                raise ExportConflict("Frontend wrote during export; preview again")
            record = {"version": 1, "before": list(map(_encode, plan["old"])),
                      "after": list(map(_encode, plan["new"]))}
            backups = self.state / "backups"
            backups.mkdir(exist_ok=True)
            backup = uuid.uuid4().hex
            _atomic(backups / f"{backup}.json", _json(record))
            _atomic(self.pending, _json(record))
            self._require_closed()
            for path, old, data in zip((self.gamelist, self.ledger), plan["old"], plan["new"]):
                if _read(path) != old:
                    raise ExportConflict("Frontend wrote during export; journal retained")
                if data is not None:
                    _atomic(path, data)
            self.pending.unlink()
            return {"changed": True, "backup": backup}
        finally:
            lock.release()

    def recover(self, backup=None):
        """Undo a partial transaction, or roll back a specified last export."""
        self._require_closed()
        lock = self._lock()
        try:
            if backup is not None and self.pending.exists():
                raise ExportConflict("Recover the pending export before rolling back")
            if backup is not None and (len(backup) != 32 or
                                       any(c not in "0123456789abcdef" for c in backup)):
                raise ValueError("Invalid backup ID")
            journal = self.state / "backups" / f"{backup}.json" if backup else self.pending
            record = json.loads(journal.read_bytes())
            if not isinstance(record, dict) or record.get("version") != 1:
                raise ValueError("Unsupported transaction version")
            for key in ("before", "after"):
                values = record.get(key)
                if (not isinstance(values, list) or len(values) != 2 or
                        any(value is not None and not isinstance(value, str) for value in values)):
                    raise ValueError("Invalid transaction")
            before, after = [list(map(_decode, record[key])) for key in ("before", "after")]
            paths = (self.gamelist, self.ledger)
            current = list(map(_read, paths))
            if backup and current != after:
                raise ExportConflict("Rollback would overwrite later frontend/export changes")
            if any(value not in (old, new) for value, old, new in zip(current, before, after)):
                raise ExportConflict("Recovery would overwrite frontend edits; journal retained")
            self._require_closed()
            if backup is not None:
                _atomic(self.pending, _json(record))
            for path, expected, data in zip(paths, current, before):
                if _read(path) != expected:
                    raise ExportConflict("Frontend wrote during recovery; journal retained")
                if data is None:
                    path.unlink(missing_ok=True)
                else:
                    _atomic(path, data)
            self.pending.unlink()
            return {"recovered": True}
        finally:
            lock.release()
