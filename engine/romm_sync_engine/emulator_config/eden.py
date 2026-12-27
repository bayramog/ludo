"""Eden's settings: qt-config.ini, and a game's own under custom."""
from .. import emulator_saves
from .base import Edit, EmulatorConfig
from .files import QtIni, read
from .languages import SWITCH_CHINESE_REGIONS


class EdenConfig(EmulatorConfig):
    key = 'eden'
    name = 'Eden'
    # The Switch's own numbers (common/settings_enums.h), the same as regions.
    languages = {
        'ja': ('0',), 'en': ('1', '12'), 'fr': ('2', '13'), 'de': ('3',), 'it': ('4',),
        'es': ('5', '14'), 'zh': ('15', '16', '6', '11'), 'ko': ('7',), 'nl': ('8',),
        'pt': ('9', '17'), 'ru': ('10',),
    }

    language_at = (QtIni, ('System', 'language_index'))
    regions = {'eu': ('2',), 'us': ('1',), 'jp': ('0',), 'kr': ('5',), 'cn': ('4',),
               'tw': ('6',), 'au': ('3',)}
    region_at = (QtIni, ('System', 'region_index'))
    chinese_regions = SWITCH_CHINESE_REGIONS

    def __init__(self, folder):
        self.folder = folder
        self.file = folder / 'qt-config.ini'

    def running(self):
        return emulator_saves.eden_is_running()

    def edits(self, at, values):
        form, key = at
        games = sorted((self.folder / 'custom').glob('*.ini'))
        # Eden reads a value only when it isn't marked as the default, which is
        # 1 for both: American English, and the USA.
        marker = ((*key[:-1], f'{key[-1]}\\default'), '1')
        return [Edit(path, form, key, values, marker=marker)
                for path in (self.file, *games)
                if path == self.file or self._own(path, key[-1])]

    @staticmethod
    def _own(game, name):
        """Does this game have its own value, instead of following Eden's?"""
        try:
            return QtIni.get(read(game), ('System', f'{name}\\use_global')) == 'false'
        except (OSError, ValueError):
            return False
