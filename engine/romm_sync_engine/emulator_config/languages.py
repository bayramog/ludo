"""The languages a console can be set to, and the one of this machine.

Codes are the two-letter ones of sync_core.LANGUAGE_NAMES, which the UI
translates. They don't tell variants apart (British or American English), so an
emulator that has several lists them all: the first is what Ludo writes, any
of them is left as it is.
"""
import os
import re
import sys
from pathlib import Path

# The order the UI lists them in.
CODES = ('fr', 'en', 'de', 'it', 'es', 'pt', 'nl', 'ja', 'ko', 'zh', 'sv', 'no',
         'da', 'fi', 'pl', 'ru', 'cs', 'hu', 'el', 'tr')

# A console's regions, in the order the UI lists them.
REGIONS = ('eu', 'us', 'jp', 'kr', 'cn', 'hk', 'tw', 'au')

# The Switch is sold with Chinese everywhere but in Japan and Korea.
SWITCH_CHINESE_REGIONS = ('cn', 'tw', 'us', 'eu', 'au')

# English for the logs and the activity rows' fallback text.
NAMES = {
    'fr': 'French', 'en': 'English', 'de': 'German', 'it': 'Italian', 'es': 'Spanish',
    'pt': 'Portuguese', 'nl': 'Dutch', 'ja': 'Japanese', 'ko': 'Korean', 'zh': 'Chinese',
    'sv': 'Swedish', 'no': 'Norwegian', 'da': 'Danish', 'fi': 'Finnish', 'pl': 'Polish',
    'ru': 'Russian', 'cs': 'Czech', 'hu': 'Hungarian', 'el': 'Greek', 'tr': 'Turkish',
}

# Steam's names for its languages (ui/app/i18n.ts has the same list).
_STEAM = {
    'english': 'en', 'french': 'fr', 'german': 'de', 'italian': 'it', 'spanish': 'es',
    'latam': 'es', 'portuguese': 'pt', 'brazilian': 'pt', 'dutch': 'nl', 'japanese': 'ja',
    'koreana': 'ko', 'schinese': 'zh', 'tchinese': 'zh', 'swedish': 'sv', 'norwegian': 'no',
    'danish': 'da', 'finnish': 'fi', 'polish': 'pl', 'russian': 'ru', 'czech': 'cs',
    'hungarian': 'hu', 'greek': 'el', 'turkish': 'tr',
}

_follow_steam = False


def follow_steam(on):
    """Set by a shell that lives in Steam: the language picked there is the
    machine's. SteamOS itself stays in English whatever the user chose."""
    global _follow_steam
    _follow_steam = bool(on)


def regions_of(language):
    """The console regions that go with a language, the one to write first.

    English is spoken in several: it keeps a console that is in one of them.
    Chinese depends on the console (EmulatorConfig.chinese_regions).
    """
    return {'en': ('us', 'eu', 'au'), 'ja': ('jp',), 'ko': ('kr',)}.get(language, ('eu',))


def _code(locale):
    """'fr' of 'fr_FR.UTF-8', '' for one that names no language here."""
    code = re.split(r'[_.@:-]', (locale or '').strip().lower())[0]
    code = {'nb': 'no', 'nn': 'no'}.get(code, code)
    return code if code in CODES else ''


def _of_steam(home):
    try:
        text = (home / '.steam/registry.vdf').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return ''
    m = re.search(r'"language"\s+"(\w+)"', text, re.I)
    return _STEAM.get(m.group(1).lower(), '') if m else ''


def _of_environment():
    # LANGUAGE is the interface's; the others can be there for formats alone.
    return next((c for name in ('LANGUAGE', 'LC_ALL', 'LC_MESSAGES', 'LANG')
                 if (c := _code(os.environ.get(name)))), '')


def _of_desktop(home):
    """KDE's setting, then the system's. The Decky plugin's own environment
    has neither."""
    for path, key in ((home / '.config/plasma-localerc', 'LANGUAGE'),
                      (home / '.config/plasma-localerc', 'LANG'),
                      (Path('/etc/locale.conf'), 'LANG'),
                      (Path('/etc/default/locale'), 'LANG')):
        try:
            text = path.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        m = re.search(rf'^{key}=["\']?([^"\'\n]*)', text, re.M)
        if m and _code(m.group(1)):
            return _code(m.group(1))
    return ''


def _of_windows():
    try:
        import ctypes
        import locale
        return _code(locale.windows_locale.get(
            ctypes.windll.kernel32.GetUserDefaultUILanguage()))
    except Exception:
        return ''


def system_language(home=None):
    """This machine's language as a code, or '' when it can't be told."""
    home = Path(home or Path.home())
    if sys.platform == 'win32':
        return _of_windows()
    return ((_of_steam(home) if _follow_steam else '')
            or _of_environment() or _of_desktop(home))
