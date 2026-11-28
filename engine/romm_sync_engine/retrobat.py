"""Read-only RetroBat inventory. No installation selection, writes or launching."""
from dataclasses import asdict, dataclass
import ctypes
import hashlib
import ntpath
import os
from pathlib import Path
import re
import string
import xml.etree.ElementTree as ET


class RetroBatError(ValueError):
    """An unavailable or ambiguous installation must not fall back to another."""


def resolve_path(value: str, base: str, *, windows: bool = False) -> str:
    """Resolve ES's ~ relative to its home, never the current user's home."""
    pathmod = ntpath if windows else os.path
    value = value.replace("\\", pathmod.sep)
    if value == "~" or value.startswith("~" + pathmod.sep):
        value = base + value[1:]
    if re.search(r"%[A-Za-z_][A-Za-z0-9_()]*%", value) or (not windows and ntpath.splitdrive(value)[0]):
        raise RetroBatError(f"Unresolved or foreign-platform path: {value}")
    if windows and ntpath.splitdrive(value)[0] and not ntpath.isabs(value):
        raise RetroBatError(f"Drive-relative path is not stable: {value}")
    absolute = pathmod.isabs(value)
    if windows and not ntpath.splitdrive(value)[0]:
        absolute = False
    return pathmod.normpath(value if absolute else pathmod.join(base, value))


def windows_drives() -> list[Path]:
    """Read mounted drive letters without probing, mounting or scanning volumes."""
    if os.name != "nt":
        return []
    mask = ctypes.windll.kernel32.GetLogicalDrives()
    if not mask:
        raise RetroBatError("Windows could not enumerate mounted drives")
    return [Path(f"{letter}:\\") for i, letter in enumerate(string.ascii_uppercase)
            if mask & (1 << i)]


def _volume_identity(path: Path) -> str:
    if os.name != "nt":
        return str(path.stat().st_dev)
    kernel = ctypes.windll.kernel32
    volume = ctypes.create_unicode_buffer(32768)
    if not kernel.GetVolumePathNameW(str(path), volume, len(volume)):
        raise RetroBatError(f"Cannot identify installation volume: {path}")
    serial = ctypes.c_ulong()
    if not kernel.GetVolumeInformationW(volume.value, None, 0, ctypes.byref(serial),
                                       None, None, None, 0):
        raise RetroBatError(f"Cannot identify installation volume: {volume.value}")
    return str(serial.value)


def root_identity(path: Path) -> str:
    try:
        anchor = f"{os.path.normcase(str(path))}|{_volume_identity(path)}|{path.stat().st_ino}"
    except OSError as exc:
        raise RetroBatError(f"Cannot identify installation: {path}") from exc
    return hashlib.sha256(anchor.encode("utf-8")).hexdigest()


def _xml(path: Path, tag: str) -> ET.Element:
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError, LookupError, ValueError) as exc:
        raise RetroBatError(f"Cannot read {path}: {exc}") from exc
    if root.tag != tag:
        raise RetroBatError(f"Expected <{tag}> in {path}")
    return root


def _config(path: Path) -> dict[str, str]:
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError) as exc:
        raise RetroBatError(f"Cannot read {path}: {exc}") from exc
    result = {}
    for line in lines:
        line = line.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if "=" not in line:
            raise RetroBatError(f"Malformed launcher setting in {path}")
        key, value = line.split("=", 1)
        result[key.strip().lower()] = value.strip().strip('"')
    return result


def _settings(path: Path) -> dict[str, str]:
    return {node.attrib["name"].strip().lower(): node.attrib["value"]
            for node in _xml(path, "config").iter()
            if "name" in node.attrib and "value" in node.attrib}


def _app_path(config: dict[str, str], local: Path, key: str) -> Path:
    base = local
    if config.get("installpath"):
        base = Path(resolve_path(config["installpath"], str(local), windows=os.name == "nt"))
        if not base.is_dir():
            raise RetroBatError(f"Launcher installpath is unavailable: {base}")
    value = config.get(key, "")
    folders = (base, base.parent / "emulators", base.parent / "system" / "emulators",
               base.parent / "system")
    if not value:
        if key == "home":
            return base / ".emulationstation"
        if key in ("roms", "bios", "saves", "screenshots"):
            return base.parent / key
        value = key
    if ntpath.isabs(value) or value.startswith("/"):
        return Path(resolve_path(value, str(base), windows=os.name == "nt"))
    for folder in folders:
        path = Path(resolve_path(value, str(folder), windows=os.name == "nt"))
        if path.is_dir():
            return path
    raise RetroBatError(f"Configured {key} path is unavailable: {value}")


def _owned_executable(root: Path, executable: Path) -> Path:
    try:
        resolved = executable.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise RetroBatError(f"Missing executable: {executable}") from exc
    if not resolved.is_relative_to(root) or not resolved.is_file() or resolved.suffix.lower() != ".exe":
        raise RetroBatError(f"Executable is not owned by {root}: {executable}")
    return resolved


@dataclass(frozen=True)
class RetroBatInstallation:
    id: str
    root: str
    version: str
    launcher: str
    home: str
    paths: dict[str, str]
    evidence: str = "inventory-only"


def inspect_installation(root: str | Path, expected_id: str | None = None) -> RetroBatInstallation:
    candidate = Path(root)
    if not candidate.is_absolute():
        raise RetroBatError("Select an absolute RetroBat installation root")
    try:
        candidate = candidate.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise RetroBatError(f"Installation is unavailable: {root}") from exc
    identity = "retrobat-" + root_identity(candidate)
    if expected_id is not None and expected_id != identity:
        raise RetroBatError("Selected installation moved or was replaced; explicitly select it again")
    local = candidate / "emulationstation"
    launcher = _owned_executable(candidate, local / "emulatorLauncher.exe")
    config = _config(local / "emulatorLauncher.cfg")
    home = _app_path(config, local, "home")
    _xml(home / "es_settings.cfg", "config")
    _xml(local / ".emulationstation" / "es_systems.cfg", "systemList")
    paths = {key: str(_app_path(config, local, key)) for key in ("roms", "bios", "saves", "screenshots")}
    for key, value in paths.items():
        if not Path(value).is_dir():
            raise RetroBatError(f"Installation {key} drive/folder is unavailable: {value}")
    paths["emulators"] = str(candidate / "emulators")
    if not Path(paths["emulators"]).is_dir():
        raise RetroBatError(f"Emulator folder is unavailable: {paths['emulators']}")
    try:
        version = (candidate / "system" / "version.info").read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeError) as exc:
        raise RetroBatError(f"Cannot read RetroBat version in {candidate}: {exc}") from exc
    return RetroBatInstallation(identity, str(candidate), version, str(launcher), str(home), paths)


def discover_installations(roots: list[str], drives: list[Path] | None = None) -> dict:
    """Bounded candidates only; nonstandard portable folders are supplied explicitly."""
    candidates = [Path(root) for root in roots]
    candidates += [drive / "RetroBat" for drive in (windows_drives() if drives is None else drives)
                   if (drive / "RetroBat").is_dir()]
    installations, errors, seen = [], [], set()
    for candidate in candidates:
        try:
            key = os.path.normcase(str(candidate.resolve()))
            if key in seen:
                continue
            seen.add(key)
            installations.append(asdict(inspect_installation(candidate)))
        except (RetroBatError, OSError, RuntimeError) as exc:
            errors.append({"root": str(candidate), "message": str(exc)})
    return {"installations": installations, "errors": errors, "selection_required": True}


def resolve_game(root: str, installation_id: str, system: str, rom: str,
                 emulator: str | None = None, core: str | None = None) -> dict:
    """Resolve frontend choices, then launcher global/system/game/argument overrides."""
    installation = inspect_installation(root, installation_id)
    local = Path(installation.root) / "emulationstation" / ".emulationstation"
    systems = _xml(local / "es_systems.cfg", "systemList")
    node = next((s for s in systems.findall("system") if s.findtext("name") == system), None)
    if node is None:
        raise RetroBatError(f"System is not in the selected installation: {system}")
    if not node.findtext("path"):
        raise RetroBatError(f"Missing ROM path for {system}")
    rom_folder = Path(resolve_path(node.findtext("path"), str(local.parent), windows=os.name == "nt"))
    if not rom_folder.is_dir():
        raise RetroBatError(f"System ROM drive/folder is unavailable: {rom_folder}")
    rom_path = Path(resolve_path(rom, str(rom_folder), windows=os.name == "nt"))
    resolved_rom, resolved_folder = rom_path.resolve(), rom_folder.resolve()
    if not rom or resolved_rom == resolved_folder or not resolved_rom.is_relative_to(resolved_folder) \
            or not rom_path.exists():
        raise RetroBatError(f"ROM is unavailable in the selected system: {rom_path}")
    emulators = node.find("emulators")
    for override in sorted(local.glob("es_systems_*.cfg")):
        match = next((s for s in _xml(override, "systemList").findall("system")
                      if s.findtext("name") == system), None)
        if match is not None and match.find("emulators") is not None and len(match.find("emulators")):
            # Directory enumeration order is not a portable precedence contract.
            if emulators is not node.find("emulators"):
                raise RetroBatError(f"Multiple emulator overrides for {system}; selection is ambiguous")
            emulators = match.find("emulators")
    if emulators is None or not len(emulators):
        raise RetroBatError(f"No emulator inventory for {system}")
    choices = list(emulators)
    selected = next((e for e in choices if any(c.get("default", "").lower() == "true"
                    for c in e.findall("cores/core"))), choices[0])
    effective = _settings(Path(installation.home) / "es_settings.cfg")
    game_key = rom_path.name.replace("=", "").replace("#", "").lower()
    for prefix in ("global.", system.lower() + ".", f'{system.lower()}["{game_key}"].'):
        effective.update({k[len(prefix):]: v for k, v in list(effective.items()) if k.startswith(prefix)})
    # ES passes emulator/core choices as command-line arguments; they win last.
    effective["emulator"] = emulator if emulator is not None else effective.get("emulator") or selected.get("name", "")
    selected = next((e for e in choices if e.get("name") == effective["emulator"]), None)
    if selected is None:
        raise RetroBatError("Emulator choice is absent from the selected installation inventory")
    cores = selected.findall("cores/core")
    selected_core = next((c.text for c in cores if c.get("default", "").lower() == "true"),
                         cores[0].text if cores else "")
    effective["core"] = core if core is not None else effective.get("core") or selected_core or ""
    if not effective["core"] and effective["emulator"] == "libretro":
        raise RetroBatError("Empty launcher choices need configgen defaults; resolution is not evidenced")
    if cores and effective["core"] not in [c.text for c in cores]:
        raise RetroBatError("Core choice is absent from the selected emulator inventory")
    config = _config(Path(installation.root) / "emulationstation" / "emulatorLauncher.cfg")
    name = "retroarch" if effective["emulator"] == "libretro" else effective["emulator"]
    if not name or any(c in name for c in "/\\:") or name in (".", ".."):
        raise RetroBatError("Invalid emulator folder name")
    emulator_folder = _app_path(config, Path(installation.root) / "emulationstation", name)
    if not emulator_folder.is_dir():
        raise RetroBatError(f"Emulator folder is unavailable: {name}")
    media = {}
    gamelist = rom_folder / "gamelist.xml"
    if gamelist.is_file():
        for game in _xml(gamelist, "gameList").findall("game"):
            game_path = resolve_path(game.findtext("path") or "", str(rom_folder), windows=os.name == "nt")
            if os.path.normcase(game_path) == os.path.normcase(str(rom_path)):
                media = {key: resolve_path(game.findtext(key), str(rom_folder), windows=os.name == "nt")
                         for key in ("image", "thumbnail", "marquee", "video", "manual")
                         if game.findtext(key)}
                break
    return {"installation": asdict(installation), "system": system, "rom": str(rom_path),
            "rom_folder": str(rom_folder), "emulator_folder": str(emulator_folder),
            "effective": {key: effective[key] for key in ("emulator", "core")}, "media": media}


def validate_executable(root: str, installation_id: str, executable: str) -> str:
    installation = inspect_installation(root, installation_id)
    path = Path(executable)
    if not path.is_absolute():
        raise RetroBatError("Executable ownership requires an absolute path")
    return str(_owned_executable(Path(installation.root), path))
