"""The cores' options, in RetroArch's own files.

A core reads one options file: the game's, else its folder's, else the core's
own (else the shared one). They don't add up, so the ones already there get
the language too, or their games would keep the core's default.
"""
from dataclasses import dataclass

from .. import paths, proc_watch
from .base import Edit, EmulatorConfig
from .files import CoreOptions
from .sony import PS4_LANGUAGES, VITA_LANGUAGES

_NAMED = {
    'ja': ('Japanese',), 'en': ('English',), 'fr': ('French',), 'es': ('Spanish',),
    'de': ('German',), 'it': ('Italian',),
}
_NAMED_10 = {**_NAMED, 'nl': ('Dutch',), 'pt': ('Portuguese',), 'ru': ('Russian',),
             'ko': ('Korean',)}


@dataclass(frozen=True)
class Core:
    # As the running core calls itself, which names its folder of options. The
    # .info file can say something else.
    folder: str
    name: str       # on screen; told apart from a standalone emulator's
    option: str
    languages: dict
    region_option: str = ''
    regions: dict | None = None     # {region: values}


# By the core's file name, without _libretro. The values are those of each
# core's own option list.
CORES = {
    'rpcs3': Core(
        'RPCS3', 'RPCS3 (RetroArch)', 'rpcs3_language',
        {'en': ('english',), 'ja': ('japanese',), 'fr': ('french',), 'es': ('spanish',),
         'de': ('german',), 'it': ('italian',), 'nl': ('dutch',), 'pt': ('portuguese',),
         'ru': ('russian',), 'ko': ('korean',), 'zh': ('chinese_simp', 'chinese_trad')},
        'rpcs3_license_area',
        {'eu': ('eu',), 'us': ('usa',), 'jp': ('jp',), 'kr': ('kr',), 'cn': ('cn',),
         'hk': ('hk',)}),
    'ppsspp': Core(
        'PPSSPP', 'PPSSPP', 'ppsspp_language',
        {**_NAMED_10, 'zh': ('Chinese Simplified', 'Chinese Traditional')}),
    'melondsds': Core(
        'melonDS DS', 'melonDS DS', 'melonds_firmware_language',
        {code: (code,) for code in ('en', 'ja', 'fr', 'de', 'it', 'es')}),
    'melonds': Core('melonDS', 'melonDS', 'melonds_language', _NAMED),
    'desmume': Core('DeSmuME', 'DeSmuME', 'desmume_firmware_language', _NAMED),
    'citra': Core(
        'Citra', 'Citra', 'citra_language',
        {**_NAMED_10, 'zh': ('Simplified Chinese', 'Traditional Chinese')}),
    'azahar': Core(
        'Azahar', 'Azahar', 'citra_language_value',
        {**_NAMED_10, 'zh': ('Simplified Chinese', 'Traditional Chinese')}),
    'dolphin': Core(
        'dolphin-emu', 'Dolphin', 'dolphin_language',
        {'ja': ('0',), 'en': ('1',), 'de': ('2',), 'fr': ('3',), 'es': ('4',), 'it': ('5',),
         'nl': ('6',), 'zh': ('7', '8'), 'ko': ('9',)}),
    'cemu': Core(
        'Cemu', 'Cemu (RetroArch)', 'cemu_console_language',
        {**_NAMED_10, 'zh': ('Chinese', 'Taiwanese')}),
    'vita3k': Core(
        'Vita3K', 'Vita3K (RetroArch)', 'vita3k_sys_lang',
        {code: tuple(map(str, numbers)) for code, numbers in VITA_LANGUAGES.items()}),
    'shadps4': Core(
        'shadPS4', 'shadPS4 (RetroArch)', 'shadps4_console_language',
        {code: tuple(map(str, numbers)) for code, numbers in PS4_LANGUAGES.items()}),
    # Still under the core's old name, reicast.
    'flycast': Core('Flycast', 'Flycast', 'reicast_language', _NAMED),
    'kronos': Core('Kronos', 'Kronos', 'kronos_language_id', _NAMED),
}


def core_key(core):
    """A core's EmulatorConfig.key: 'core_ppsspp'."""
    return f'core_{core}'


class CoreConfig(EmulatorConfig):

    def __init__(self, core, retroarch):
        self.core = CORES[core]
        self.key = core_key(core)
        self.name = self.core.name
        self.languages = self.core.languages
        self.language_at = (CoreOptions, (self.core.option,))
        self.regions = self.core.regions or {}
        self.region_at = (CoreOptions, (self.core.region_option,))
        self._retroarch = retroarch
        # RetroArch starts a core's file from the shared one as well.
        self.file, self.seed, self._games = (
            retroarch.all_core_option_files(self.core.folder) or (None, None, []))

    def running(self):
        return (self._retroarch.emulator_process_running()
                or proc_watch.retroarch_is_running(paths.app_id()))

    def edits(self, at, values):
        return [Edit(path, *at, values) for path in (self.file, *self._games)]
