"""Cemu's settings: settings.xml. A game has no language of its own there,
and the Wii U's region is the game's."""
from .. import emulator_saves
from .base import EmulatorConfig
from .files import XmlTag


class CemuConfig(EmulatorConfig):
    key = 'cemu'
    name = 'Cemu'
    # The console's numbers (config/CemuConfig.h, CafeConsoleLanguage).
    languages = {
        'ja': ('0',), 'en': ('1',), 'fr': ('2',), 'de': ('3',), 'it': ('4',), 'es': ('5',),
        'zh': ('6', '11'), 'ko': ('7',), 'nl': ('8',), 'pt': ('9',), 'ru': ('10',),
    }

    language_at = (XmlTag, ('content', 'console_language'))

    def __init__(self, settings_file):
        self.file = settings_file

    def running(self):
        return emulator_saves.cemu_is_running()
