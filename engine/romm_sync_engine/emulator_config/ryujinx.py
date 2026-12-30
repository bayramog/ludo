"""Ryujinx's settings: Config.json, and a game's own under games/<id>."""
from .. import emulator_saves
from .base import Edit, EmulatorConfig
from .files import Json
from .languages import SWITCH_CHINESE_REGIONS


class RyujinxConfig(EmulatorConfig):
    key = 'ryujinx'
    name = 'Ryujinx'
    # The names of its Language and Region enums.
    languages = {
        'ja': ('Japanese',), 'en': ('AmericanEnglish', 'BritishEnglish'),
        'fr': ('French', 'CanadianFrench'), 'de': ('German',), 'it': ('Italian',),
        'es': ('Spanish', 'LatinAmericanSpanish'),
        'zh': ('SimplifiedChinese', 'TraditionalChinese', 'Chinese', 'Taiwanese'),
        'ko': ('Korean',), 'nl': ('Dutch',), 'pt': ('Portuguese', 'BrazilianPortuguese'),
        'ru': ('Russian',),
    }

    language_at = (Json, ('system_language',))
    regions = {'eu': ('Europe',), 'us': ('USA',), 'jp': ('Japan',), 'kr': ('Korea',),
               'cn': ('China',), 'tw': ('Taiwan',), 'au': ('Australia',)}
    region_at = (Json, ('system_region',))
    chinese_regions = SWITCH_CHINESE_REGIONS

    def __init__(self, folder):
        self.folder = folder
        self.file = folder / 'Config.json'

    def running(self):
        return emulator_saves.ryujinx_is_running()

    def edits(self, at, values):
        games = sorted((self.folder / 'games').glob('*/Config.json'))
        return [Edit(path, *at, values, add=path == self.file)
                for path in (self.file, *games)]
