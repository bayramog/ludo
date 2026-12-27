"""Which emulators are here, and which one a game starts on.

``retroarch`` is the RetroArchInterface: it knows what is installed.
"""
import os
from pathlib import Path

from .. import cemu_saves, eden_config, rpcs3_standalone, ryujinx, shadps4
from ..retrodeck_xemu import APP_ID, EXECUTABLE as RETRODECK
from .cemu import CemuConfig
from .eden import EdenConfig
from .retroarch import CORES, CoreConfig
from .rpcs3 import Rpcs3Config
from .ryujinx import RyujinxConfig
from .shadps4 import ShadPs4Config
from .vita3k import Vita3kConfig

# RetroDECK's own emulators, which the list of standalone ones leaves out.
_RETRODECK_PLATFORMS = ('ps3', 'psvita')


def _retrodeck_config(name):
    return Path.home() / '.var/app' / APP_ID / 'config' / name


def _rpcs3(executable, _settings):
    return Rpcs3Config(_retrodeck_config('rpcs3') if executable == RETRODECK
                       else rpcs3_standalone.config_dir(executable))


def _eden(executable, _settings):
    return EdenConfig(eden_config.config_dir_for(executable))


def _ryujinx(executable, settings):
    return RyujinxConfig(ryujinx.data_dir_for(executable, settings))


def _cemu(executable, _settings):
    return CemuConfig(cemu_saves.install_for(executable).settings_file)


def _shadps4(executable, _settings):
    folder = shadps4.data_dir(executable)
    return ShadPs4Config(folder) if folder else None


def _vita3k(executable, _settings):
    return Vita3kConfig(_retrodeck_config('Vita3K')) if executable == RETRODECK else None


_STANDALONE = {'rpcs3': _rpcs3, 'eden': _eden, 'ryujinx': _ryujinx, 'cemu': _cemu,
               'shadps4': _shadps4, 'vita3k': _vita3k}


def standalone(key, executable, settings=None):
    """The settings of the standalone emulator at ``executable``, or None for
    one Ludo has nothing to set in."""
    make = _STANDALONE.get(key)
    return make(str(executable), settings) if make and executable else None


def installed(retroarch):
    """Every emulator and core here that has settings Ludo knows."""
    found = {}
    statuses = [retroarch.standalone_emulator_status('', slug) for slug in _RETRODECK_PLATFORMS]
    # RetroDECK's RPCS3 plays its PS3 games even with another one installed.
    statuses = [s for s in statuses if s.get('executable') == RETRODECK]
    for status in statuses + retroarch.standalone_emulators_status():
        if status['installed'] and status['key'] not in found:
            config = standalone(status['key'], status['executable'], retroarch.settings)
            if config:
                found[config.key] = config
    if retroarch.retroarch_executable:
        for core in sorted(set(retroarch.get_available_cores()) & set(CORES)):
            config = CoreConfig(core, retroarch)
            found[config.key] = config
    return list(found.values())


def for_command(retroarch, command, platform_name, platform_slug=None):
    """The emulator a launch command starts, or None."""
    if '-L' in command[:-1]:
        core = os.path.basename(command[command.index('-L') + 1]).split('_libretro')[0]
        return CoreConfig(core, retroarch) if core in CORES else None
    status = retroarch.standalone_emulator_status(platform_name, platform_slug)
    return standalone(status.get('key'), status.get('executable'), retroarch.settings)
