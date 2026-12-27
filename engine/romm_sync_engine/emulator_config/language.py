"""The language games start in and their console's region: the user's choices,
and applying them.

Ludo writes them into each emulator's settings when the user picks them, and
checks them again whenever it starts a game or the emulators in use change: one
installed, updated or changed outside Ludo is put right then. Only the values
an emulator's ``edits`` list are touched.

The region goes with the language unless the emulator has one of its own.
What each value was before is kept, so that "don't change" puts it back.
"""
import logging
import threading

from .. import activity_log
from ..i18n_msg import Msg
from . import registry
from .apply import (ALREADY, CHANGED, FAILED, RESTORED, RUNNING, UNTOUCHED,
                    apply, changed_by_ludo, restore)
from .languages import CODES, NAMES, REGIONS, system_language

SECTION = 'EmulatorLanguage'
REGION_SECTION = 'EmulatorRegion'
DEFAULT = 'default'     # the choice every emulator follows unless it has its own
FOLLOW = ''             # an emulator's choice: that one; a region's: the language
OFF = 'off'
SYSTEM = 'system'

# Their names in what apply() keeps.
LANGUAGE = 'language'
REGION = 'region'

UNSUPPORTED = 'unsupported'     # the console doesn't have that language

log = logging.getLogger(__name__)
_lock = threading.RLock()


class EmulatorLanguage:

    def __init__(self, retroarch, settings, used=None):
        """``used`` is {key: name} of the emulators and cores that run the
        user's games. The choice for all is for those."""
        self._retroarch = retroarch
        self._settings = settings
        self._used = used or {}

    # ── the choices ─────────────────────────────────────────────────────────

    def choice(self, emulator=DEFAULT):
        """The choice as it was made: OFF, SYSTEM, a code, or FOLLOW."""
        value = (self._settings.get(SECTION, emulator, '') or '').strip().lower()
        if value in (OFF, SYSTEM) or value in CODES:
            return value
        return OFF if emulator == DEFAULT else FOLLOW

    def wanted(self, emulator):
        """The language this emulator should be in, or '' to leave it alone."""
        choice = self.choice(emulator) or self.choice()
        if choice == SYSTEM:
            return system_language()
        return '' if choice == OFF else choice

    def region_choice(self, emulator):
        """An emulator's own region, or FOLLOW for the one of its language."""
        value = (self._settings.get(REGION_SECTION, emulator, '') or '').strip().lower()
        return value if value in REGIONS else FOLLOW

    def _regions_wanted(self, config):
        """The regions that will do, the one to write first, or []."""
        choice = self.region_choice(config.key)
        if choice in config.regions:
            return [choice]
        return self._regions_of_language(config)

    def _regions_of_language(self, config):
        language = self.wanted(config.key)
        return config.regions_for(language) if language in config.languages else []

    # ── what the UI asks ────────────────────────────────────────────────────

    def describe(self):
        """Every emulator here, its choices, and what it is set to now. Those
        in use that have nothing to set are under 'others'."""
        self._settings.refresh()
        return self._describe(registry.installed(self._retroarch))

    def _describe(self, here):
        settable = {config.key for config in here}
        emulators = []
        for config in here:
            language, region = self._current(config)
            by_language = self._regions_of_language(config)
            emulators.append({
                'key': config.key, 'name': config.name, 'used': config.key in self._used,
                'choice': self.choice(config.key), 'language': language,
                'languages': [c for c in CODES if c in config.languages],
                'region_choice': self.region_choice(config.key), 'region': region,
                # The one it has when it follows the language, '' for its own.
                'region_auto': (region if region in by_language
                                else by_language[0] if by_language else ''),
                'regions': [r for r in REGIONS if r in config.regions],
            })
        return {'choice': self.choice(), 'system': system_language(), 'emulators': emulators,
                'others': [{'key': key, 'name': name} for key, name in self._used.items()
                           if key not in settable],
                'languages': [c for c in CODES
                              if any(c in e['languages'] for e in emulators)]}

    def choose(self, emulator, choice):
        """Save a language choice and apply it. Returns describe(), and as
        'results' [{'key', 'name', 'status'}], one per emulator it is for."""
        allowed = (OFF, SYSTEM, *CODES) + (() if emulator == DEFAULT else (FOLLOW,))
        if choice not in allowed:
            raise ValueError(f'unknown language: {choice!r}')
        return self._save(SECTION, LANGUAGE, emulator, choice)

    def choose_region(self, emulator, region):
        """The same for the region of one emulator."""
        if emulator == DEFAULT or region not in (FOLLOW, *REGIONS):
            raise ValueError(f'unknown region: {region!r} for {emulator!r}')
        return self._save(REGION_SECTION, REGION, emulator, region)

    def _save(self, section, option, emulator, choice):
        # Looked for outside the lock: a launch waits for that one.
        here = registry.installed(self._retroarch)
        with _lock:
            self._settings.refresh()
            config = next((c for c in here if c.key == emulator), None)
            if emulator != DEFAULT and not config:
                raise ValueError(f'unknown emulator: {emulator!r}')
            if option == REGION and choice not in (FOLLOW, *config.regions):
                raise ValueError(f'{emulator} has no region {choice!r}')
            self._settings.set(section, emulator, choice)
            log.info(f'[{option.upper()}] {emulator}: {choice or "follows"}')
            targets = [config] if config else [
                c for c in self._concerned(here) if self.choice(c.key) == FOLLOW]
            results = [(c, *self._apply(c, option)) for c in targets]
            now = self._describe(here)
        self._record(results)
        return {**now, 'results': [{'key': c.key, 'name': c.name, 'status': status}
                                   for c, status, _ in results
                                   if config or c.key in self._used]}

    def _concerned(self, here):
        """Those in use, and those that were when Ludo changed them: they are
        put back, or follow, with the others."""
        changed = changed_by_ludo(LANGUAGE) | changed_by_ludo(REGION)
        return [c for c in here if c.key in self._used or c.key in changed]

    # ── what Ludo asks when the emulators in use change ─────────────────────

    def settle(self):
        """Put every emulator in use in its language, if it isn't: one the user
        starts playing on gets what was chosen before. Returns {key: status}."""
        here = registry.installed(self._retroarch)
        with _lock:
            if not self.in_use():
                return {}
            results = [(c, *self._apply(c)) for c in self._concerned(here)]
        self._record([r for r in results if r[1] in (CHANGED, RESTORED)])
        return {c.key: status for c, status, _ in results}

    # ── what a launch asks ──────────────────────────────────────────────────

    def check(self, command, platform_name, platform_slug=None):
        """Put right the emulator ``command`` starts, if it isn't."""
        with _lock:
            if not self.in_use():
                return None
            config = registry.for_command(self._retroarch, command, platform_name, platform_slug)
            if not config:
                return None
            status, option = self._apply(config)
        if status in (CHANGED, RESTORED):
            self._record([(config, status, option)])
        return status

    # ── applying ────────────────────────────────────────────────────────────

    def in_use(self):
        """Is anything asked for, or left to put back?"""
        self._settings.refresh()
        config = self._settings.config
        chosen = [c for section in (SECTION, REGION_SECTION) if section in config
                  for c in config[section].values()]
        return (any(c not in (FOLLOW, OFF) for c in chosen)
                or bool(changed_by_ludo(LANGUAGE) or changed_by_ludo(REGION)))

    @staticmethod
    def _current(config):
        """(language, region) the emulator has now, '' when it doesn't say."""
        try:
            text = config.text()
            if text is None:
                return '', ''

            def now(at, table):
                value = at[0].get(text, at[1]) if table else None
                return next((code for code, values in table.items() if value in values), '')
            return now(config.language_at, config.languages), now(config.region_at, config.regions)
        except Exception as e:      # its file can hold anything
            log.warning(f'[LANGUAGE] {config.key}: cannot read its settings: {e}')
            return '', ''

    def _apply(self, config, asked=LANGUAGE):
        """Both settings of one emulator. Returns what came of it, and which of
        the two that is about: ``asked``, unless only the other has news."""
        # The region first: undone in this order, both end as they began.
        done = {REGION: UNTOUCHED}
        if config.regions:
            regions = self._regions_wanted(config)
            done[REGION] = self._set(config, REGION, config.region_at, regions, config.regions)
        language = self.wanted(config.key)
        supported = language in config.languages
        done[LANGUAGE] = self._set(config, LANGUAGE, config.language_at,
                                   [language] if supported else [], config.languages)
        if language and not supported and done[LANGUAGE] in (RESTORED, UNTOUCHED):
            done[LANGUAGE] = UNSUPPORTED
        other = REGION if asked == LANGUAGE else LANGUAGE
        if done[asked] not in (FAILED, RUNNING) and (
                done[other] in (FAILED, RUNNING)
                or done[asked] in (ALREADY, UNTOUCHED) and done[other] in (CHANGED, RESTORED)):
            return done[other], other
        return done[asked], asked

    @staticmethod
    def _set(config, option, at, codes, table):
        """Give one setting the value of one of ``codes``, or its own back."""
        try:
            if codes:
                values = tuple(v for code in codes for v in table[code])
                status = apply(config, option, config.edits(at, values))
            else:
                status = restore(config, option)
        except Exception as e:      # one emulator must not stop the others
            log.error(f'[{option.upper()}] {config.key}: could not set '
                      f'{codes[0] if codes else "it back"}: {e}',
                      exc_info=not isinstance(e, (OSError, ValueError)))
            status = FAILED
        log.info(f'[{option.upper()}] {config.key}: {codes[0] if codes else "left alone"}: {status}')
        return status

    # ── Recent Activity ─────────────────────────────────────────────────────

    def _record(self, results):
        """A row per language: emulators can each have their own."""
        languages = dict.fromkeys(self.wanted(c.key) for c, *_ in results)
        for language in languages:
            self._record_one([r for r in results if self.wanted(r[0].key) == language], language)

    @staticmethod
    def _record_one(results, language):
        name = NAMES.get(language, '')
        # The UI names the language itself, from its code (tMsg).
        for kind, option, statuses, title in (
                ('emulator_config', LANGUAGE, (CHANGED,),
                 Msg('engine.activity.emulatorLanguage', f'Game language set to {name}',
                     lang=language)),
                ('emulator_config', LANGUAGE, (RESTORED,),
                 Msg('engine.activity.emulatorLanguageRestored', 'Game language put back')),
                ('error', LANGUAGE, (FAILED, RUNNING),
                 Msg('engine.activity.emulatorLanguageFailed', 'Game language not changed')),
                ('emulator_config', REGION, (CHANGED, RESTORED),
                 Msg('engine.activity.emulatorRegion', 'Console region changed')),
                ('error', REGION, (FAILED, RUNNING),
                 Msg('engine.activity.emulatorRegionFailed', 'Console region not changed'))):
            names = ', '.join(c.name for c, status, about in results
                              if about == option and status in statuses)
            if names:
                activity_log.record(kind, title, names)
