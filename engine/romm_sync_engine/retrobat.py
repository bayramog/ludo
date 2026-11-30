"""Read-only RetroBat inventory. No installation selection, writes or launching."""
from dataclasses import asdict, dataclass
import ctypes
import hashlib
import ntpath
import os
from pathlib import Path
import stat
import time
import string
import xml.etree.ElementTree as ET

from .paths import _validate_directory_name


class RetroBatError(ValueError):
    """An unavailable or ambiguous installation must not fall back to another."""


def resolve_path(value: str, base: str, *, windows: bool = False, home: str | None = None) -> str:
    """Resolve paths without CWD or environment expansion; ES supplies its own home."""
    pathmod = ntpath if windows else os.path
    if not isinstance(value, str) or not value or "\0" in value:
        raise RetroBatError("Path must be a nonempty string without NUL characters")
    if not pathmod.isabs(base) or (windows and not ntpath.splitdrive(base)[0]):
        raise RetroBatError("Path resolution requires an absolute base")
    value = value.replace("\\", pathmod.sep)
    if windows:
        value = value.replace("/", "\\")
    if home is not None:
        value = value.replace("%HOME%", home)
        if value == "~" or value.startswith("~" + pathmod.sep):
            value = home + value[1:]
    if not windows and ntpath.splitdrive(value)[0]:
        raise RetroBatError(f"Unresolved or foreign-platform path: {value}")
    drive, tail = ntpath.splitdrive(value)
    if windows and drive.endswith(":") and not tail.startswith(("\\", "/")):
        raise RetroBatError(f"Drive-relative path is not stable: {value}")
    if windows:
        if drive and not drive.startswith("\\\\") and drive[0] not in string.ascii_letters:
            raise RetroBatError(f"Invalid drive letter: {value}")
        unc = drive[8:] if drive.upper().startswith("\\\\?\\UNC\\") else (
            drive[2:] if drive.startswith("\\\\") and not drive.startswith("\\\\?\\") else None)
        if unc is not None:
            parts = unc.split("\\")
            if len(parts) != 2 or not all(parts):
                raise RetroBatError(f"Incomplete UNC path: {value}")
        if drive.startswith("\\\\.\\") or (drive.startswith("\\\\?\\") and
                not (len(drive) == 6 and drive[4] in string.ascii_letters and drive[5] == ":"
                     or drive[4:].upper().startswith("UNC\\"))):
            raise RetroBatError(f"Device paths are not installation paths: {value}")
        try:
            for part in tail.split("\\"):
                if part and part not in (".", ".."):
                    _validate_directory_name(part)
        except ValueError as exc:
            raise RetroBatError(f"Invalid Windows path: {value}") from exc
    absolute = pathmod.isabs(value)
    if windows and not ntpath.splitdrive(value)[0]:
        absolute = False
    return pathmod.normpath(value if absolute else pathmod.join(base, value))


def _is_directory(path: Path) -> bool:
    try:
        return stat.S_ISDIR(path.stat().st_mode)
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise RetroBatError(f"Cannot inspect folder {path}: {exc}") from exc


def _absolute_path(value: str | Path) -> Path:
    if not isinstance(value, (str, Path)):
        raise RetroBatError("Select an absolute filesystem path")
    path = Path(value)
    if not path.is_absolute():
        raise RetroBatError("Select an absolute filesystem path")
    return Path(resolve_path(str(path), path.anchor, windows=os.name == "nt"))


def windows_drives() -> list[Path]:
    """Read mounted drive letters without probing, mounting or scanning volumes."""
    if os.name != "nt":
        return []
    mask = ctypes.windll.kernel32.GetLogicalDrives()
    if not mask:
        raise RetroBatError("Windows could not enumerate mounted drives")
    return [Path(f"{letter}:\\") for i, letter in enumerate(string.ascii_uppercase)
            if mask & (1 << i)]


# GetDriveTypeW values. windows_drives() itself does not filter on type:
# a RetroBat install on a removable volume (SD card, Ally's D:) must stay
# visible to discovery. The bundled-RetroArch probe below only skips
# network and optical drives so a disconnected share cannot stall
# emulator detection on every status poll.
DRIVE_UNKNOWN, DRIVE_NO_ROOT_DIR = 0, 1
DRIVE_REMOVABLE, DRIVE_FIXED, DRIVE_REMOTE = 2, 3, 4
DRIVE_CDROM, DRIVE_RAMDISK = 5, 6
_QUICK_PROBE_DRIVE_TYPES = (DRIVE_REMOVABLE, DRIVE_FIXED, DRIVE_RAMDISK)

BUNDLED_RETROARCH_RELATIVE = Path("emulators") / "retroarch" / "retroarch.exe"


def windows_drive_ok_for_quick_probe(drive: Path, kind: int | None = None) -> bool:
    """Accept fixed, removable, and ramdisk volumes; fail open if type is unknown.

    `kind` is the GetDriveTypeW result. Tests pass it directly; production
    queries the volume. Removable is included on purpose — do not treat an
    SD card as missing.
    """
    if kind is None:
        if os.name != "nt":
            return True
        try:
            kind = ctypes.windll.kernel32.GetDriveTypeW(str(drive))
        except Exception:
            return True
    if kind in (DRIVE_UNKNOWN, DRIVE_NO_ROOT_DIR):
        return True
    return kind in _QUICK_PROBE_DRIVE_TYPES


def retrobat_roots_from_paths(paths) -> list[Path]:
    """Walk configured rom/save/BIOS paths up to a folder named RetroBat."""
    found, seen = [], set()
    for raw in paths or []:
        if not raw:
            continue
        path = Path(raw)
        for candidate in (path, *path.parents):
            if candidate.name.lower() != "retrobat":
                continue
            key = str(candidate).casefold()
            if key not in seen:
                seen.add(key)
                found.append(candidate)
            break
    return found


def bundled_retroarch(root: str | Path) -> Path | None:
    """Portable RetroArch shipped at <RetroBat>/emulators/retroarch/retroarch.exe."""
    exe = Path(root) / BUNDLED_RETROARCH_RELATIVE
    try:
        return exe if exe.is_file() else None
    except OSError:
        return None


def retrobat_root_for_bundled_exe(exe: str | Path | None) -> Path | None:
    if not exe:
        return None
    path = Path(exe)
    if len(path.parts) < 4:
        return None
    tail = tuple(part.lower() for part in path.parts[-3:])
    if tail != ("emulators", "retroarch", "retroarch.exe"):
        return None
    if path.parts[-4].lower() != "retrobat":
        return None
    return path.parents[2]


def path_is_in_bundled_retroarch_tree(path: str | Path, exe: str | Path | None) -> bool:
    root = retrobat_root_for_bundled_exe(exe)
    if root is None or not path:
        return False
    try:
        return Path(path).resolve() == root.resolve() or Path(path).resolve().is_relative_to(root.resolve())
    except (OSError, RuntimeError, ValueError):
        return False


def discover_bundled_retroarch(roots: list[str] | None = None,
                               drives: list[Path] | None = None) -> list[Path]:
    """Return bundled retroarch.exe paths under known or standard RetroBat roots.

    When `drives` is omitted on Windows, letters come from windows_drives()
    (no type filter there) and only then network/optical letters are skipped.
    Tests pass an explicit drive list and are not typed.
    """
    candidates = list(retrobat_roots_from_paths(roots or []))
    if drives is None:
        scan = [d for d in windows_drives() if windows_drive_ok_for_quick_probe(d)]
    else:
        scan = list(drives)
    for drive in scan:
        candidates.append(Path(drive) / "RetroBat")
    exes, seen = [], set()
    for root in candidates:
        exe = bundled_retroarch(root)
        if exe is None:
            continue
        key = str(exe).casefold()
        if key in seen:
            continue
        seen.add(key)
        exes.append(exe)
    return exes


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


def _xml(path: Path, tag: str) -> ET.Element:
    try:
        # Read then parse in memory so a slow or locked path (SD card,
        # Defender) cannot pin an open handle inside ElementTree.parse.
        root = ET.fromstring(Path(path).read_bytes())
    except (OSError, ET.ParseError, UnicodeError, LookupError) as exc:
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
    result = {}
    for node in _xml(path, "config").iter():
        if "name" in node.attrib and "value" in node.attrib:
            key = node.attrib["name"].strip().lower()
            if node.attrib["value"]:
                result[key] = node.attrib["value"]
            else:
                result.pop(key, None)
    return result


def _launcher_base(config: dict[str, str], local: Path) -> Path:
    base = local
    if config.get("installpath"):
        if not Path(config["installpath"]).is_absolute():
            raise RetroBatError("Launcher installpath must be absolute; relative values depend on launch CWD")
        base = Path(resolve_path(config["installpath"], str(local), windows=os.name == "nt"))
        if not _is_directory(base):
            raise RetroBatError(f"Launcher installpath is unavailable: {base}")
    return base


def _app_path(config: dict[str, str], local: Path, key: str) -> Path:
    base = _launcher_base(config, local)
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
        if _is_directory(path):
            return path
    raise RetroBatError(f"Configured {key} path is unavailable: {value}")


def _owned_executable(root: Path, executable: Path) -> Path:
    try:
        resolved = executable.resolve(strict=True)
        mode = resolved.stat().st_mode
    except (OSError, RuntimeError) as exc:
        raise RetroBatError(f"Missing executable or inaccessible executable: {executable}: {exc}") from exc
    if not resolved.is_relative_to(root) or not stat.S_ISREG(mode) or resolved.suffix.lower() != ".exe":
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


def root_identity(candidate: Path) -> str:
    try:
        anchor = f"{os.path.normcase(str(candidate))}|{_volume_identity(candidate)}|{candidate.stat().st_ino}"
    except OSError as exc:
        raise RetroBatError(f"Cannot identify installation: {candidate}") from exc
    return hashlib.sha256(anchor.encode("utf-8")).hexdigest()


def _installation_identity(candidate: Path) -> str:
    return "retrobat-" + root_identity(candidate)


def inspect_installation(root: str | Path, expected_id: str | None = None) -> RetroBatInstallation:
    candidate = _absolute_path(root)
    try:
        candidate = candidate.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise RetroBatError(f"Installation is unavailable: {root}") from exc
    identity = _installation_identity(candidate)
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
        if not _is_directory(Path(value)):
            raise RetroBatError(f"Installation {key} drive/folder is unavailable: {value}")
    base = _launcher_base(config, local)
    emulator_roots = (base.parent / "emulators", base.parent / "system" / "emulators")
    emulator_root = next((path for path in emulator_roots if _is_directory(path)), None)
    if emulator_root is None:
        raise RetroBatError(f"Emulator folder is unavailable in {base.parent}")
    paths["emulators"] = str(emulator_root)
    try:
        version = (candidate / "system" / "version.info").read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeError) as exc:
        raise RetroBatError(f"Cannot read RetroBat version in {candidate}: {exc}") from exc
    if _installation_identity(candidate) != identity:
        raise RetroBatError("Selected installation was replaced during inspection; explicitly select it again")
    return RetroBatInstallation(identity, str(candidate), version, str(launcher), str(home), paths)


SCAN_BUDGET_SECONDS = 2.5
WELL_KNOWN_RETROBAT_PARENTS = ("Games", "Emulation")


def windows_installation_hints(environ=None) -> list[Path]:
    """PATH and well-known Start Menu locations; registry when winreg is present.

    Read-only. Failures are ignored so a missing Start Menu or registry key
    cannot hide a folder the drive scan already found.
    """
    env = environ if environ is not None else os.environ
    found, seen = [], set()

    def _add(path: Path):
        key = str(path).casefold()
        if key in seen:
            return
        seen.add(key)
        found.append(path)

    for entry in (env.get("PATH") or "").split(os.pathsep):
        if not entry:
            continue
        exe = Path(entry) / "RetroBat.exe"
        try:
            if not exe.is_file():
                continue
        except OSError:
            continue
        _add(exe.parent)
        if exe.parent.name.lower() != "retrobat" and exe.parent.parent.name.lower() == "retrobat":
            _add(exe.parent.parent)

    programdata = env.get("PROGRAMDATA") or ""
    appdata = env.get("APPDATA") or ""
    for base in (
        Path(programdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
    ):
        for rel in (("RetroBat",), ("RetroBat", "RetroBat")):
            folder = base.joinpath(*rel)
            try:
                if folder.is_dir() and folder.name.lower() == "retrobat":
                    _add(folder)
            except OSError:
                continue

    if os.name == "nt":
        try:
            import winreg
        except ImportError:
            winreg = None
        if winreg is not None:
            uninstall = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
            wow = r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"
            for hive, prefix in (
                (winreg.HKEY_LOCAL_MACHINE, uninstall),
                (winreg.HKEY_CURRENT_USER, uninstall),
                (winreg.HKEY_LOCAL_MACHINE, wow),
            ):
                try:
                    root = winreg.OpenKey(hive, prefix)
                except OSError:
                    continue
                try:
                    i = 0
                    while i < 512:
                        try:
                            name = winreg.EnumKey(root, i)
                        except OSError:
                            break
                        i += 1
                        try:
                            key = winreg.OpenKey(root, name)
                        except OSError:
                            continue
                        try:
                            display, _ = winreg.QueryValueEx(key, "DisplayName")
                            location, _ = winreg.QueryValueEx(key, "InstallLocation")
                        except OSError:
                            continue
                        finally:
                            key.Close()
                        if isinstance(display, str) and "retrobat" in display.lower() and location:
                            _add(Path(location))
                finally:
                    root.Close()
    return found


def scan_windows_retrobat_candidates(
    drives: list[Path],
    *,
    hints: list[Path] | None = None,
    budget: float = SCAN_BUDGET_SECONDS,
    listdir=None,
    isdir=None,
    clock=time.monotonic,
    drive_ok=None,
) -> tuple[list[Path], list[dict]]:
    """Shallow, time-budgeted RetroBat roots on fixed and removable volumes.

    Checks <drive>:/RetroBat, <drive>:/Games/RetroBat, <drive>:/Emulation/RetroBat
    and one extra directory level (<drive>:/*/RetroBat). Network and optical
    volumes are skipped. A hung listdir/stat is bounded only by the overall
    budget; callers should keep isdir/listdir short in tests.
    """
    isdir = isdir or (lambda path: _is_directory(Path(path)))
    listdir = listdir or (lambda path: os.listdir(path))
    drive_ok = drive_ok or windows_drive_ok_for_quick_probe
    deadline = clock() + max(0.0, float(budget))
    found, errors, seen = [], [], set()

    def remaining() -> bool:
        return clock() < deadline

    def accept(path: Path) -> None:
        key = str(path).casefold()
        if key in seen or not remaining():
            return
        try:
            if not isdir(path):
                return
        except RetroBatError as exc:
            errors.append({"root": str(path), "message": str(exc)})
            return
        except OSError:
            return
        if not remaining():
            return
        seen.add(key)
        found.append(Path(path))

    for hint in hints or []:
        if not remaining():
            break
        accept(Path(hint))

    skip_children = {"retrobat", *(name.lower() for name in WELL_KNOWN_RETROBAT_PARENTS)}
    for drive in drives:
        if not remaining():
            break
        try:
            if not drive_ok(Path(drive)):
                continue
        except Exception:
            continue
        accept(Path(drive) / "RetroBat")
        for parent in WELL_KNOWN_RETROBAT_PARENTS:
            accept(Path(drive) / parent / "RetroBat")
        if not remaining():
            break
        try:
            names = listdir(Path(drive))
        except RetroBatError as exc:
            errors.append({"root": str(drive), "message": str(exc)})
            names = []
        except OSError:
            names = []
        for name in names:
            if not remaining():
                break
            if str(name).lower() in skip_children:
                continue
            accept(Path(drive) / name / "RetroBat")
    return found, errors


def discover_installations(roots: list[str], drives: list[Path] | None = None) -> dict:
    """Bounded candidates; nonstandard roots can also come from a shallow drive scan."""
    if not isinstance(roots, list) or any(not isinstance(root, str) for root in roots):
        raise RetroBatError("Installation roots must be a list of absolute paths")
    candidates = list(roots)
    installations, errors, seen = [], [], set()
    scan = windows_drives() if drives is None else list(drives)
    hints = windows_installation_hints() if drives is None and os.name == "nt" else []
    found, scan_errors = scan_windows_retrobat_candidates(scan, hints=hints)
    errors.extend(scan_errors)
    for path in found:
        candidates.append(str(path))
    for candidate in candidates:
        try:
            installation = inspect_installation(candidate)
            key = installation.id
            if key in seen:
                continue
            seen.add(key)
            installations.append(asdict(installation))
        except (RetroBatError, OSError) as exc:
            errors.append({"root": str(candidate), "message": str(exc)})
    return {"installations": installations, "errors": errors, "selection_required": True}


def resolve_game(root: str, installation_id: str, system: str, rom: str,
                 emulator: str | None = None, core: str | None = None) -> dict:
    """Resolve launcher global/system/game/argument overrides without configgen guesses."""
    if not isinstance(installation_id, str) or not installation_id:
        raise RetroBatError("An explicit installation ID is required")
    if not isinstance(system, str) or not system:
        raise RetroBatError("A system name is required")
    if any(value is not None and not isinstance(value, str) for value in (emulator, core)):
        raise RetroBatError("Emulator and core choices must be strings")
    installation = inspect_installation(root, installation_id)
    local = Path(installation.root) / "emulationstation" / ".emulationstation"
    systems = _xml(local / "es_systems.cfg", "systemList")
    node = next((s for s in systems.findall("system") if s.findtext("name") == system), None)
    if node is None:
        raise RetroBatError(f"System is not in the selected installation: {system}")
    if not node.findtext("path"):
        raise RetroBatError(f"Missing ROM path for {system}")
    rom_folder = Path(resolve_path(node.findtext("path"), str(local.parent),
                                   windows=os.name == "nt", home=str(local.parent)))
    if not _is_directory(rom_folder):
        raise RetroBatError(f"System ROM drive/folder is unavailable: {rom_folder}")
    rom_path = Path(resolve_path(rom, str(rom_folder), windows=os.name == "nt"))
    try:
        contained = rom_path.resolve(strict=True).is_relative_to(rom_folder.resolve(strict=True))
    except (OSError, RuntimeError) as exc:
        raise RetroBatError(f"ROM is unavailable: {rom_path}: {exc}") from exc
    if not contained:
        raise RetroBatError(f"ROM is unavailable in the selected system: {rom_path}")
    emulators = node.find("emulators")
    try:
        override_paths = sorted(path for path in local.iterdir()
                                if path.name.lower().startswith("es_systems_")
                                and path.name.lower().endswith(".cfg"))
    except OSError as exc:
        raise RetroBatError(f"Cannot enumerate system overrides: {local}: {exc}") from exc
    for override in override_paths:
        match = next((s for s in _xml(override, "systemList").findall("system")
                      if s.findtext("name") == system), None)
        if match is not None and match.find("emulators") is not None and len(match.find("emulators")):
            # Directory enumeration order is not a portable precedence contract.
            if emulators is not node.find("emulators"):
                raise RetroBatError(f"Multiple emulator overrides for {system}; selection is ambiguous")
            emulators = match.find("emulators")
    if emulators is None or not len(emulators):
        raise RetroBatError(f"No emulator inventory for {system}")
    choices = emulators.findall("emulator")
    effective = _settings(Path(installation.home) / "es_settings.cfg")
    game_key = rom_path.name.replace("=", "").replace("#", "").lower()
    for prefix in ("global.", system.lower() + ".", f'{system.lower()}["{game_key}"].'):
        effective.update({k[len(prefix):]: v for k, v in list(effective.items()) if k.startswith(prefix)})
    for key, value in (("emulator", emulator), ("core", core)):
        if value:
            effective[key] = value
    if not effective.get("emulator") or not effective.get("core"):
        raise RetroBatError("Missing launcher choices need embedded configgen defaults; pass evidenced frontend choices")
    selected = next((e for e in choices if e.get("name") == effective["emulator"]), None)
    if selected is None:
        raise RetroBatError("Emulator choice is absent from the selected installation inventory")
    cores = selected.findall("cores/core")
    if cores and effective["core"] not in [c.text for c in cores]:
        raise RetroBatError("Core choice is absent from the selected emulator inventory")
    config = _config(Path(installation.root) / "emulationstation" / "emulatorLauncher.cfg")
    name = "retroarch" if effective["emulator"] == "libretro" else effective["emulator"]
    try:
        _validate_directory_name(name)
    except ValueError as exc:
        raise RetroBatError("Invalid emulator folder name") from exc
    emulator_folder = _app_path(config, Path(installation.root) / "emulationstation", name)
    if not _is_directory(emulator_folder):
        raise RetroBatError(f"Emulator folder is unavailable: {name}")
    media = {}
    gamelist = rom_folder / "gamelist.xml"
    try:
        has_gamelist = stat.S_ISREG(gamelist.stat().st_mode)
    except FileNotFoundError:
        has_gamelist = False
    except OSError as exc:
        raise RetroBatError(f"Cannot inspect gamelist: {gamelist}: {exc}") from exc
    if has_gamelist:
        for game in _xml(gamelist, "gameList").findall("game"):
            if not game.findtext("path"):
                raise RetroBatError(f"Missing game path in {gamelist}")
            game_path = resolve_path(game.findtext("path"), str(rom_folder),
                                     windows=os.name == "nt", home=str(local.parent))
            if os.path.normcase(game_path) == os.path.normcase(str(rom_path)):
                media = {key: resolve_path(game.findtext(key), str(rom_folder),
                                          windows=os.name == "nt", home=str(local.parent))
                         for key in ("image", "thumbnail", "marquee", "video", "manual")
                         if game.findtext(key)}
                break
    inspect_installation(root, installation_id)
    return {"installation": asdict(installation), "system": system, "rom": str(rom_path),
            "rom_folder": str(rom_folder), "emulator_folder": str(emulator_folder),
            "effective": {key: effective[key] for key in ("emulator", "core")}, "media": media}


def validate_executable(root: str, installation_id: str, executable: str) -> str:
    if not isinstance(installation_id, str) or not installation_id:
        raise RetroBatError("An explicit installation ID is required")
    installation = inspect_installation(root, installation_id)
    path = _owned_executable(Path(installation.root), _absolute_path(executable))
    inspect_installation(root, installation_id)
    return str(path)
