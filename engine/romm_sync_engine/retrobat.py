"""RetroBat's frontend argv contract, not a runtime/configuration generator.

Installation discovery supplies the selected root and effective systems file;
the frontend supplies its resolved runtime and current SDL player assignments.
Nothing here guesses a RomM mapping or rewrites RetroBat configuration.
"""
from dataclasses import dataclass
import logging
from pathlib import Path, PureWindowsPath
import platform
import re
import subprocess
import threading
from typing import Callable
import uuid
import xml.etree.ElementTree as ET

from .paths import _validate_directory_name


# Hardware-emulation inventory from RetroBat 8.3.1, not a support claim.
# Native/storefront games, source ports and fantasy consoles are not admitted.
HARDWARE_EMULATORS = frozenset("""
altirra amiberry amigaforever applewin arcadeduck ares azahar bigpemu bizhawk
blastem capriceforever cemu chihiro chihiro-gun citra citron cxbx daphne demul
desmume dolphin dolphin-triforce dosbox dosbox-pure dosbox-staging duckstation
eden eka2l1 exodos fbneo flycast gopher64 groovymame gsplus hatari hbmame hypseus
jgenesis jynx jzintv kega-fusion kronos libretro linuxloader m2emulator magicengine
mame64 mandarine mednafen melonds mesen mgba mupen64 nosgba openmsx oricutron
pcsx2 pcsx2x6 phoenix play ppsspp project64 psxmame raine redream rpcs3 ryujinx
shadps4 simcoupe simple64 singe2 snes9x ssf stella sudachi supermodel teknoparrot
tsugaru vita3k winuae xemu xemu-chihiro xenia xenia-canary xenia-edge xenia-manager
xm6pro xroar yabasanshiro ymir yuzu zesarux zinc
""".split())
HARDWARE_SYSTEMS = frozenset("""
3do 3ds actionmax adam advision amiga1200 amiga4000 amiga500 amigacd32 amigacdtv
amstradcpc apfm1000 apple2 apple2gs aquarius arcadia archimedes arduboy astrocade
atari2600 atari5200 atari7800 atari800 atarist atom atomiswave bbcmicro bk c128
c16 c20 c64 camplynx casloopy cassettevision cave cdi channelf chihiro coco
colecovision cplus4 cps1 cps2 cps3 crvision daphne dice dos dragon32 dreamcast
electron enterprise exodos exowin3x exowin9x fbneo fds fm7 fmtowns gaelco gamate
gamecom gamecube gamegear gamepock gb gb2players gba gba2players gbc gbc2players
gmaster gp32 gw gx4000 hbmame hikaru intellivision j2me jaguar jaguarcd laseractive
lcdgames lindbergh lynx mame mastersystem megacd megadrive megadrive-msu megaduck
model2 model3 msx1 msx2 msx2+ msxturbor multivision n64 n64dd namco2x6 namco3xx
naomi naomi2 nds neogeo neogeo64 neogeocd nes ngage ngp ngpc odyssey2 oricatmos
p2000t pc88 pc98 pcengine pcenginecd pcfx pegasus pet pokemini ps2 ps3 ps4 psp
psvita psx pv1000 samcoupe satellaview saturn scv sega32x segastv sg1000 sgb
sgb-msu1 singe snes snes-msu1 spectravideo sufami supergrafx supervision supracan
switch teknoparrot thomson ti99 triforce tutor tvgames uzebox vc4000 vectrex vg5k
virtualboy vsmile wii wiiu wswan wswanc x1 x68000 xbox xbox360 xegs zinc zx81
zxspectrum
""".split())


def _text(value, label, *, empty=False):
    if (not isinstance(value, str) or (not value and not empty)
            or value.startswith("-") or any(c in value for c in "\0\r\n")):
        raise ValueError(f"Invalid RetroBat {label}")
    return value


def _integer(value, label, minimum=0, maximum=65535):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"Invalid RetroBat {label}")
    return value


def _absolute(value, label):
    path = Path(_text(value, label))
    if not path.is_absolute():
        raise ValueError(f"RetroBat {label} must be an absolute path")
    if platform.system() == "Windows":
        windows = PureWindowsPath(value)
        if str(windows).startswith("\\\\.\\"):
            raise ValueError(f"RetroBat {label} must not be a Windows device path")
        for component in windows.parts[1:]:
            if component not in (".", ".."):
                try:
                    _validate_directory_name(component)
                except ValueError as exc:
                    raise ValueError(f"Invalid RetroBat {label}: {exc}") from exc
    return path.resolve(strict=True)


def _launcher_settings(config):
    settings = {}
    for line in config.read_text(encoding="utf-8-sig").splitlines():
        if line.lstrip().startswith(("#", ";")):
            continue
        key, separator, value = line.partition("=")
        if separator:
            key = key.strip().lower()
            value = value.strip().removeprefix('"').removesuffix('"')
            if value:
                settings[key] = value
            else:
                settings.pop(key, None)
    return settings


@dataclass(frozen=True)
class Controller:
    player: int
    index: int
    guid: str
    name: str
    nbbuttons: int
    nbhats: int
    nbaxes: int
    path: str = ""

    def argv(self):
        _integer(self.player, "player", 1, 8)
        _integer(self.index, "controller index")
        if not isinstance(self.guid, str) or not re.fullmatch(r"[0-9a-fA-F]{32}", self.guid):
            raise ValueError("RetroBat controller GUID must be a 32-digit SDL GUID")
        _text(self.name, "controller name")
        _text(self.path, "controller path", empty=True)
        args = []
        for key in ("index", "guid", "name", "nbbuttons", "nbhats", "nbaxes"):
            value = getattr(self, key)
            if key.startswith("nb"):
                _integer(value, key)
            args.extend((f"-p{self.player}{key}", str(value)))
        if self.path:
            args.extend((f"-p{self.player}path", self.path))
        return args


@dataclass(frozen=True)
class LaunchContext:
    system: str
    emulator: str
    core: str
    rom: str
    gameinfo: str
    systems_file: str
    controllers: tuple[Controller, ...]

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("RetroBat needs a resolved frontend launch context")
        expected = {"system", "emulator", "core", "rom", "gameinfo",
                    "systems_file", "controllers"}
        if set(data) != expected or not isinstance(data["controllers"], list):
            raise ValueError("Incomplete or unknown RetroBat launch context fields")
        controllers = []
        for item in data["controllers"]:
            if not isinstance(item, dict):
                raise ValueError("Invalid RetroBat controller assignment")
            try:
                controllers.append(Controller(**item))
            except TypeError as exc:
                raise ValueError("Incomplete or unknown RetroBat controller fields") from exc
        return cls(**{k: v for k, v in data.items() if k != "controllers"},
                   controllers=tuple(controllers))


@dataclass(frozen=True)
class LaunchCommand:
    argv: tuple[str, ...]
    cwd: Path


def build_launch_command(root: Path, context: LaunchContext) -> LaunchCommand:
    root = _absolute(str(root), "installation root")
    home = root / "emulationstation"
    executable = (home / "emulatorLauncher.exe").resolve(strict=True)
    if (executable.parent != home or executable.name.lower() != "emulatorlauncher.exe"
            or not executable.is_file()):
        raise ValueError("RetroBat launcher must belong to the selected installation")
    config = (home / "emulatorLauncher.cfg").resolve(strict=True)
    if config.parent != home or not config.is_file():
        raise ValueError("RetroBat launcher configuration must belong to the selected installation")
    settings_home = home / ".emulationstation"
    if settings_home.resolve(strict=True) != settings_home:
        raise ValueError("RetroBat frontend configuration must belong to the selected installation")
    settings = _launcher_settings(config)
    install_path = settings.get("installpath")
    if install_path and (home / install_path.replace("\\", "/")).resolve(strict=True) != home:
        raise ValueError("RetroBat launcher installpath must identify the selected installation")
    settings_path = Path(settings.get("home", ".emulationstation").replace("\\", "/"))
    if (home / settings_path).resolve(strict=True) != settings_home:
        raise ValueError("RetroBat launcher home must identify this installation's frontend configuration")
    systems = _absolute(context.systems_file, "effective systems file")
    if (systems.parent != settings_home
            or not re.fullmatch(r"es_systems(?:_[^/\\]+)?\.cfg", systems.name, re.IGNORECASE)):
        raise ValueError("RetroBat systems file must belong to the selected installation")
    for key in ("system", "emulator", "core"):
        _text(getattr(context, key), key, empty=key == "core")
    if context.system not in HARDWARE_SYSTEMS or context.emulator not in HARDWARE_EMULATORS:
        raise ValueError("This RetroBat runtime is outside the hardware-emulation scope")
    systems_xml = ET.parse(systems).getroot()
    if systems_xml.tag != "systemList":
        raise ValueError("RetroBat systems XML must contain a systemList")
    system = next((s for s in systems_xml.findall("system")
                   if s.findtext("name") == context.system), None)
    if system is None or system.findtext("hardware") not in {
            None, "console", "portable", "arcade", "computer", "extension"}:
        raise ValueError("RetroBat system is absent or outside the hardware-emulation scope")
    emulator = next((e for e in system.findall("emulators/emulator")
                     if e.get("name") == context.emulator), None)
    if emulator is None:
        raise ValueError("Selected RetroBat emulator is absent from the effective systems file")
    cores = [c.text or "" for c in emulator.findall("cores/core")]
    if context.core not in (cores or [""]):
        raise ValueError("Selected RetroBat core is absent from the effective systems file")
    rom = _absolute(context.rom, "ROM")
    if not rom.is_file() and not rom.is_dir():
        raise ValueError("RetroBat ROM must be a file or directory")
    if rom.suffix.lower() == ".decomp":
        raise ValueError("RetroBat decomp titles are outside the hardware-emulation scope")
    gameinfo = _absolute(context.gameinfo, "game-info XML")
    xml = ET.parse(gameinfo).getroot()
    if xml.tag != "gameList" or len(xml.findall("game")) != 1:
        raise ValueError("RetroBat game-info XML must describe exactly one game")
    players = [c.player for c in context.controllers]
    if len(set(players)) != len(players):
        raise ValueError("Duplicate RetroBat controller player assignment")
    indexes = [c.index for c in context.controllers]
    if len(set(indexes)) != len(indexes):
        raise ValueError("Duplicate RetroBat SDL controller index")
    args = [str(executable), "-gameinfo", str(gameinfo)]
    for controller in context.controllers:
        args.extend(controller.argv())
    args.extend(("-system", context.system, "-emulator", context.emulator,
                 "-core", context.core, "-rom", str(rom)))
    return LaunchCommand(tuple(args), home)


class RetroBatLauncher:
    """Own only children launched by this instance; never scan or kill by name.

    A started launcher is not proof of a playable emulator. Status remains
    observable on status polling, including late non-zero exits. This
    does not define what happens to games when the shell/backend closes.
    """

    def __init__(self, root: Path):
        self.root = Path(root)
        self._lock = threading.Lock()
        self._process = None
        self._status = None
        self._records = {}

    def status(self, launch_id=None):
        with self._lock:
            self._observe_exit()
            status = self._records.get(launch_id) if launch_id else self._status
            if not status:
                return {"success": False, "message": "RetroBat launch is not owned by this backend"}
            return dict(status)

    def _observe_exit(self):
        if self._process is None:
            return
        try:
            code = self._process.poll()
        except OSError as exc:
            self._status.update(
                success=False, state="observation_failed",
                message=f"Could not observe the owned RetroBat launcher: {exc}")
            logging.error("RetroBat pid=%s observation failed: %s", self._process.pid, exc)
            return
        if code is None:
            return
        message = ("RetroBat launcher exited successfully; emulator readiness is not verified"
                   if code == 0 else
                   f"RetroBat launcher failed (exit code {code}). "
                   "Check emulationstation/emulatorLauncher.log, the selected "
                   "runtime/core, BIOS and frontend controller configuration.")
        self._status.update(success=code == 0, state="exited", exit_code=code, message=message)
        logging.log(logging.INFO if code == 0 else logging.ERROR,
                    "RetroBat pid=%s exited with code %s", self._process.pid, code)
        self._process = None

    def launch(self, context: LaunchContext, *, before_spawn: Callable[[], None] | None = None):
        if platform.system() != "Windows":
            raise RuntimeError("RetroBat launching requires Windows; Linux and Decky use their existing launcher")
        command = build_launch_command(self.root, context)
        with self._lock:
            self._observe_exit()
            if self._process is not None:
                raise RuntimeError("A RetroBat launch is already owned by this backend")
            if before_spawn is not None:
                before_spawn()
            try:
                process = subprocess.Popen(
                    list(command.argv), cwd=command.cwd, shell=False,
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, close_fds=True)
            except OSError as exc:
                logging.error("RetroBat could not start the selected launcher: %s", exc)
                raise RuntimeError(f"Could not start RetroBat: {exc}. "
                                   "Check the selected installation, executable permissions, "
                                   "file sharing locks and path/command length.") from exc
            self._process = process
            self._status = {
                "success": True, "launch_id": uuid.uuid4().hex,
                "pid": process.pid, "state": "running", "exit_code": None,
                "system": context.system, "emulator": context.emulator, "core": context.core,
                "cwd": str(command.cwd),
                "message": "RetroBat launcher started; emulator readiness is not verified",
            }
            status = self._status
            self._records[status["launch_id"]] = status
            while len(self._records) > 20:
                del self._records[next(iter(self._records))]
            logging.info("RetroBat launcher started: pid=%s system=%s emulator=%s core=%s",
                         process.pid, context.system, context.emulator, context.core)
        try:
            process.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            pass
        except OSError as exc:
            logging.error("RetroBat pid=%s startup observation failed: %s", process.pid, exc)
        return self.status(status["launch_id"])
