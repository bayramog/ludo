"""RPCS3's settings: config.yml, and a game's own under custom_configs."""
from .. import ps3_games
from .base import Edit, EmulatorConfig
from .files import Yaml


class Rpcs3Config(EmulatorConfig):
    key = 'rpcs3'
    name = 'RPCS3'
    # As written in the file, from emu/system_config_types.cpp.
    languages = {
        'ja': ('Japanese',), 'en': ('English (US)', 'English (UK)'), 'fr': ('French',),
        'es': ('Spanish',), 'de': ('German',), 'it': ('Italian',), 'nl': ('Dutch',),
        'pt': ('Portuguese (Portugal)', 'Portuguese (Brazil)'), 'ru': ('Russian',),
        'ko': ('Korean',), 'zh': ('Chinese (Simplified)', 'Chinese (Traditional)'),
        'fi': ('Finnish',), 'sv': ('Swedish',), 'da': ('Danish',), 'no': ('Norwegian',),
        'pl': ('Polish',), 'tr': ('Turkish',),
    }

    language_at = (Yaml, ('System', 'Language'))
    regions = {'eu': ('SCEE',), 'us': ('SCEA',), 'jp': ('SCEJ',), 'kr': ('SCEK',),
               'cn': ('SCH',), 'hk': ('SCEH',)}
    region_at = (Yaml, ('System', 'License Area'))

    def __init__(self, folder):
        self.folder = folder
        self.file = folder / 'config.yml'

    def running(self):
        return ps3_games.is_running()

    def edits(self, at, values):
        games = sorted((self.folder / 'custom_configs').glob('config_*.yml'))
        return [Edit(path, *at, values, add=path == self.file)
                for path in (self.file, *games)]
