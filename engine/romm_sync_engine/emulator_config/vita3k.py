"""Vita3K's settings: config.yml, and a game's own under config."""
from .. import retrodeck_vita3k
from .base import Edit, EmulatorConfig
from .files import XmlAttribute, Yaml
from .sony import VITA_LANGUAGES


class Vita3kConfig(EmulatorConfig):
    key = 'vita3k'
    name = 'Vita3K'
    languages = {code: tuple(map(str, numbers)) for code, numbers in VITA_LANGUAGES.items()}

    language_at = (Yaml, ('sys-lang',))

    def __init__(self, folder):
        self.folder = folder
        self.file = folder / 'config.yml'

    def running(self):
        return retrodeck_vita3k.is_running()

    def edits(self, at, values):
        return [Edit(self.file, *at, values)] + [
            Edit(game, XmlAttribute, ('system', *at[1]), values, add=False)
            for game in sorted((self.folder / 'config').glob('config_*.xml'))]
