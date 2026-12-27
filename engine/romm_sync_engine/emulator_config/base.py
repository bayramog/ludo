"""What an emulator's module describes."""
from dataclasses import dataclass
from pathlib import Path

from . import files
from .languages import regions_of


@dataclass(frozen=True)
class Edit:
    """One value a settings file should have.

    ``values`` are the ones that will do: the first is written when the file
    has none of them.
    """
    path: Path
    format: type            # one of files.FORMATS
    key: tuple
    values: tuple
    # Add the entry to a file that lacks it. Off for a game's own settings:
    # one that says nothing about this follows the emulator's.
    add: bool = True
    # (key, default) for an emulator that keeps an entry beside each value to
    # say whether it is the default, and then ignores the value. The two are
    # written, and put back, together.
    marker: tuple | None = None


class EmulatorConfig:
    """One installed emulator and its settings. A subclass per emulator."""

    key = ''                # as Ludo names it, and in the user's settings
    name = ''
    # Its own settings file, as opposed to those of its games. It may not be
    # there yet: ``seed`` is what the emulator then starts it from, a file that
    # may be missing too. Without one, a missing file is left alone.
    file = None
    seed = None
    # {language code: the emulator's values for it, the one to write first},
    # and where ``file`` has it: (format, key).
    languages = {}
    language_at = None
    # The same for the console's region, by the codes of languages.REGIONS. An
    # emulator that has none follows its games'.
    regions = {}
    region_at = None
    # The regions whose consoles speak Chinese, the one to write first.
    chinese_regions = ('hk', 'cn')

    def running(self):
        """Is it open? It would write its own settings back when it closes."""
        return False

    def text(self):
        """What ``file`` holds, or None when there is nothing to change yet."""
        if self.file is None:
            return None
        if self.file.is_file():
            return files.read(self.file)
        if self.seed is None:
            return None
        return files.read(self.seed) if self.seed.is_file() else ''

    def edits(self, at, values):
        """The Edits that give the setting ``at`` (format, key) one of
        ``values``, in the emulator's file and in those of the games that have
        settings of their own."""
        return [Edit(self.file, *at, values)]

    def regions_for(self, language):
        """The regions that go with a language here, the one to write first."""
        regions = self.chinese_regions if language == 'zh' else regions_of(language)
        return [r for r in regions if r in self.regions]
