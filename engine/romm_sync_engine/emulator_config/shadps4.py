"""shadPS4's settings: config.json, and a game's own under custom_configs."""
from .. import shadps4
from .base import Edit, EmulatorConfig
from .files import Json
from .sony import PS4_LANGUAGES


class ShadPs4Config(EmulatorConfig):
    key = shadps4.KEY
    name = 'shadPS4'
    languages = PS4_LANGUAGES

    language_at = (Json, ('General', 'console_language'))

    def __init__(self, folder):
        self.folder = folder
        self.file = folder / 'config.json'

    def running(self):
        return shadps4.is_running()

    def edits(self, at, values):
        games = sorted((self.folder / 'custom_configs').glob('*.json'))
        return [Edit(path, *at, values, add=path == self.file)
                for path in (self.file, *games)]
