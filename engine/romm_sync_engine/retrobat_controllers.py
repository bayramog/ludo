"""Connected-gamepad list for RetroBat Play, in EmulationStation's format.

Play must pass the same -pNindex/-pNguid/-pNname/-pNpath/-pNnbbuttons/
-pNnbhats/-pNnbaxes pairs that EmulationStation sends to emulatorLauncher.
Those GUID strings are how RetroBat looks up per-device mappings in
es_input.cfg. This module only enumerates; it does not write or copy any
controller configuration.

On Windows the joysticks are read from the selected installation's
emulationstation/SDL2.dll so the backend, name and driver-hint byte match
what RetroBat itself uses. Stock SDL 2.26+ stores a CRC of the device name
in GUID bytes 2-3; Batocera/RetroBat force that field to zero (see
batocera's sdl2 005-crc-is-zero.patch) so existing es_input.cfg entries
keep matching. The same zeroing is applied here after the live SDL GUID
is read, and both values are logged.
"""
from __future__ import annotations

import ctypes
import logging
import sys
from ctypes import c_char_p, c_int, c_uint8, c_uint32, c_void_p
from pathlib import Path

from .retrobat_launcher import Controller

log = logging.getLogger(__name__)

SDL_INIT_JOYSTICK = 0x00000200
_MAX_PLAYERS = 8


class _SDL_JoystickGUID(ctypes.Structure):
    _fields_ = [("data", c_uint8 * 16)]


def retrobat_guid_string(sdl_guid: bytes) -> str:
    """32-digit lowercase GUID with the name-CRC field cleared.

    EmulationStation / emulatorLauncher and es_input.cfg use this form,
    not stock SDL 2.26+ GUIDs that embed a CRC in bytes 2-3.
    """
    if not isinstance(sdl_guid, (bytes, bytearray)) or len(sdl_guid) != 16:
        raise ValueError("SDL joystick GUID must be 16 bytes")
    data = bytearray(sdl_guid)
    data[2] = 0
    data[3] = 0
    return data.hex()


def sdl_library_path(installation) -> Path | None:
    """The SDL2.dll that belongs to this RetroBat emulationstation folder."""
    root = Path(getattr(installation, "root", installation))
    dll = (root / "emulationstation" / "SDL2.dll")
    try:
        dll = dll.resolve()
    except OSError:
        return None
    if dll.name.lower() != "sdl2.dll" or dll.parent.name.lower() != "emulationstation":
        return None
    if dll.parent.parent != root.resolve() and dll.parent.parent.resolve() != root.resolve():
        # Keep the library inside the selected installation.
        try:
            dll.relative_to(root.resolve())
        except ValueError:
            return None
    return dll if dll.is_file() else None


def enumerate_connected_controllers(installation) -> tuple[Controller, ...]:
    """Player-order gamepads for a RetroBat launch, or () if none / unavailable."""
    if sys.platform != "win32":
        log.info(
            "RetroBat launch: gamepad enumeration is Windows-only on this "
            "platform (%s); emulatorLauncher will get no -pN* controller pairs",
            sys.platform)
        return ()
    dll_path = sdl_library_path(installation)
    if dll_path is None:
        log.warning(
            "RetroBat launch: no emulationstation/SDL2.dll under %s; "
            "emulatorLauncher will get no -pN* controller pairs",
            getattr(installation, "root", installation))
        return ()
    try:
        devices = _read_sdl_joysticks(dll_path)
    except Exception as exc:
        log.warning(
            "RetroBat launch: failed to enumerate gamepads via %s: %s; "
            "emulatorLauncher will get no -pN* controller pairs",
            dll_path, exc)
        return ()
    if not devices:
        log.warning(
            "RetroBat launch: no gamepads found via %s; "
            "emulatorLauncher will get no -pN* controller pairs",
            dll_path)
        return ()
    if len(devices) > _MAX_PLAYERS:
        log.warning(
            "RetroBat launch: %s gamepads found, using the first %s in SDL order",
            len(devices), _MAX_PLAYERS)
        devices = devices[:_MAX_PLAYERS]
    controllers = []
    for i, dev in enumerate(devices, start=1):
        guid = retrobat_guid_string(dev["guid"])
        log.info(
            "RetroBat launch: p%s name=%r guid=%s sdl_guid=%s index=%s "
            "buttons=%s hats=%s axes=%s path=%r",
            i, dev["name"], guid, dev["guid"].hex(), dev["index"],
            dev["nbbuttons"], dev["nbhats"], dev["nbaxes"], dev["path"])
        controllers.append(Controller(
            player=i,
            index=dev["index"],
            guid=guid,
            name=dev["name"],
            nbbuttons=dev["nbbuttons"],
            nbhats=dev["nbhats"],
            nbaxes=dev["nbaxes"],
            path=dev["path"],
        ))
    return tuple(controllers)


def _decode_cstr(value) -> str:
    if not value:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return str(value)


def _read_sdl_joysticks(dll_path: Path) -> list[dict]:
    """Snapshot connected joysticks from a specific SDL2.dll (Windows)."""
    dll = ctypes.WinDLL(str(dll_path))

    def bind(name, restype, argtypes):
        fn = getattr(dll, name)
        fn.restype = restype
        fn.argtypes = argtypes
        return fn

    sdl_init_sub = bind("SDL_InitSubSystem", c_int, [c_uint32])
    sdl_quit_sub = bind("SDL_QuitSubSystem", None, [c_uint32])
    sdl_was_init = bind("SDL_WasInit", c_uint32, [c_uint32])
    sdl_get_error = bind("SDL_GetError", c_char_p, [])
    sdl_num = bind("SDL_NumJoysticks", c_int, [])
    sdl_name = bind("SDL_JoystickNameForIndex", c_char_p, [c_int])
    sdl_guid = bind("SDL_JoystickGetDeviceGUID", _SDL_JoystickGUID, [c_int])
    sdl_open = bind("SDL_JoystickOpen", c_void_p, [c_int])
    sdl_close = bind("SDL_JoystickClose", None, [c_void_p])
    sdl_nbuttons = bind("SDL_JoystickNumButtons", c_int, [c_void_p])
    sdl_nhats = bind("SDL_JoystickNumHats", c_int, [c_void_p])
    sdl_naxes = bind("SDL_JoystickNumAxes", c_int, [c_void_p])
    sdl_path = getattr(dll, "SDL_JoystickPathForIndex", None)
    if sdl_path is not None:
        sdl_path.restype = c_char_p
        sdl_path.argtypes = [c_int]

    already = bool(sdl_was_init(SDL_INIT_JOYSTICK))
    if not already:
        if sdl_init_sub(SDL_INIT_JOYSTICK) != 0:
            raise RuntimeError(_decode_cstr(sdl_get_error()) or "SDL_InitSubSystem failed")
    try:
        count = sdl_num()
        if count < 0:
            raise RuntimeError(_decode_cstr(sdl_get_error()) or "SDL_NumJoysticks failed")
        devices = []
        for index in range(count):
            name = _decode_cstr(sdl_name(index)) or f"Unknown controller {index}"
            guid = bytes(sdl_guid(index).data)
            path = _decode_cstr(sdl_path(index)) if sdl_path is not None else ""
            joystick = sdl_open(index)
            if not joystick:
                log.warning(
                    "RetroBat launch: SDL_JoystickOpen(%s) failed (%s); skipping",
                    index, _decode_cstr(sdl_get_error()))
                continue
            try:
                devices.append({
                    "index": index,
                    "name": name,
                    "guid": guid,
                    "path": path,
                    "nbbuttons": int(sdl_nbuttons(joystick)),
                    "nbhats": int(sdl_nhats(joystick)),
                    "nbaxes": int(sdl_naxes(joystick)),
                })
            finally:
                sdl_close(joystick)
        return devices
    finally:
        if not already:
            sdl_quit_sub(SDL_INIT_JOYSTICK)
