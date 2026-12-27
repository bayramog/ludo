"""The language numbers the PS Vita and the PS4 share
(SCE_SYSTEM_PARAM_LANG_*)."""

LANGUAGES = {
    'ja': (0,), 'en': (1, 18), 'fr': (2, 22), 'es': (3, 20), 'de': (4,), 'it': (5,), 'nl': (6,),
    'pt': (7, 17), 'ru': (8,), 'ko': (9,), 'zh': (11, 10), 'fi': (12,), 'sv': (13,),
    'da': (14,), 'no': (15,), 'pl': (16,), 'tr': (19,),
}
# The Vita stops at Turkish; these came with the PS4.
PS4_LANGUAGES = {**LANGUAGES, 'cs': (23,), 'hu': (24,), 'el': (25,)}
VITA_LANGUAGES = {code: tuple(n for n in numbers if n < 20)
                  for code, numbers in LANGUAGES.items()}
