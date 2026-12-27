"""Making an emulator's settings what a list of Edits says, and undoing it.

What every value was before is kept in emulator_config.json, by option (the
language is one) so that undoing one leaves the others alone:

    {option: {emulator: [{'file', 'format', 'keys', 'original', 'written'}]}}

``original`` has a value per key. ``written`` is a list of those: what Ludo
last wrote, and until a write is known to have worked, what it wrote before.
Anything else in the file is the user's doing, and stays.
"""
import json
import logging
from pathlib import Path

from .. import paths
from . import files

# What came of it for one emulator.
CHANGED = 'changed'
ALREADY = 'already'
RESTORED = 'restored'       # the values from before Ludo are back
UNTOUCHED = 'untouched'     # there was nothing to put back
RUNNING = 'running'         # open: it would undo the change on closing
NO_CONFIG = 'no-config'     # never opened, so it has no settings yet
FAILED = 'failed'

log = logging.getLogger(__name__)


def _valid(entry):
    return (isinstance(entry, dict) and isinstance(entry.get('file'), str)
            and entry.get('format') in files.FORMATS
            and all(isinstance(entry.get(k), list) for k in ('keys', 'original', 'written'))
            and len(entry['keys']) == len(entry['original'])
            and all(isinstance(k, list) and k for k in entry['keys']))


class _Originals:
    """One option's values from before, for every emulator. One file for every
    profile, as they share the emulators."""

    def __init__(self, option):
        self._path = paths.machine_dir() / 'emulator_config.json'
        self._option = option
        self._read()

    def _read(self):
        # Any other error is raised: taken for an empty record, the next one
        # kept would replace it.
        try:
            data = json.loads(self._path.read_text(encoding='utf-8'))
        except FileNotFoundError:
            data = {}
        except ValueError as e:
            aside = self._path.with_name(self._path.name + '.damaged')
            log.error(f'{self._path} is damaged, moved to {aside.name}: {e}')
            self._path.replace(aside)
            data = {}
        self._data = data if isinstance(data, dict) else {}
        self._mine = self._data.get(self._option)
        if not isinstance(self._mine, dict):
            self._mine = self._data[self._option] = {}

    def emulators(self):
        return {emulator for emulator, entries in self._mine.items() if entries}

    def of(self, emulator):
        entries = self._mine.get(emulator)
        return [e for e in entries if _valid(e)] if isinstance(entries, list) else []

    def keep(self, emulator, entries):
        self._read()        # the desktop app and the plugin can both be open
        if entries:
            self._mine[emulator] = entries
        else:
            self._mine.pop(emulator, None)
        files.write(self._path, json.dumps(self._data, indent=2))


def changed_by_ludo(option):
    """The emulators that have something to put back."""
    return _Originals(option).emulators()


def _show(keys, values):
    return ', '.join(f'{"/".join(k)}={v!r}' for k, v in zip(keys, values))


def _change(text, edit):
    """(new text, keys, values before, values after), or None when the text
    is fine as it is."""
    marker, default = edit.marker or (None, None)
    keys = [edit.key, marker] if marker else [edit.key]
    before = [edit.format.get(text, k) for k in keys]
    if before[0] in edit.values:
        # Marked or not, the default is the default.
        if not marker or before[0] == default or before[1] == 'false':
            return None
    elif before[0] is None and not edit.add:
        return None
    after = [before[0] if before[0] in edit.values else edit.values[0]]
    if marker:      # as the emulator writes it, or it would look like the user's
        after.append('true' if after[0] == default else 'false')
    for key, value in zip(keys, after):
        text = edit.format.put(text, key, value)
    return text, keys, before, after


def _followed(config, entries, edits, own):
    """What a game's setting is when it only repeats the emulator's: the value
    of that one now, before Ludo, and those Ludo wrote. A game with another has
    it by choice. None when the emulator's was never set: there is no telling."""
    edit = next((e for e in edits if e.path == config.file), None)
    now = edit and edit.format.get(own, edit.key)
    if now is None:
        return None
    values = [now]
    for entry in entries:
        values += [entry['original'][0], *(w[0] for w in entry['written'] if w)]
    return values


def _moved(raw):
    """Was one of these files written since it was read?"""
    for path, text in raw.items():
        try:
            if files.read(path) != text:
                return True
        except (OSError, ValueError):
            return True
    return False


def apply(config, option, edits, again=True):
    """Make ``config``'s files say what ``edits`` do. Raises when its own can't
    be; a game's that can't is left out, and so is one with a setting of its
    own."""
    own = config.text()
    if own is None:
        return NO_CONFIG
    texts, changes = {config.file: own}, []
    raw = dict(texts)
    entries = _Originals(option).of(config.key)
    followed = _followed(config, [e for e in entries if e['file'] == str(config.file)], edits, own)
    for edit in edits:
        try:
            if edit.path not in texts:
                texts[edit.path] = raw[edit.path] = files.read(edit.path)
            if edit.path != config.file and followed is not None:
                has = edit.format.get(texts[edit.path], edit.key)
                ours = [v for e in entries if e['file'] == str(edit.path)
                        and e['keys'][0] == list(edit.key)
                        for v in (e['original'][0], *(w[0] for w in e['written'] if w))]
                if has is not None and has not in (*followed, *ours):
                    continue
            change = _change(texts[edit.path], edit)
        except (OSError, ValueError) as e:
            if edit.path == config.file:
                raise
            log.warning(f'[{option.upper()}] {config.key}: left {edit.path} alone: {e}')
            continue
        if change:
            texts[edit.path], *values = change
            changes.append((edit, *values))
    if not changes:
        return ALREADY
    if config.running():
        return RUNNING
    if again and _moved({edit.path: raw[edit.path] for edit, *_ in changes}):
        return apply(config, option, edits, again=False)    # it saved as it closed

    originals = _Originals(option)
    entries = originals.of(config.key)
    touched = []
    for edit, keys, before, after in changes:
        file, names = str(edit.path), [list(k) for k in keys]
        entry = next((e for e in entries if (e['file'], e['keys']) == (file, names)), None)
        if entry is None or before not in entry['written']:
            if entry:
                entries.remove(entry)       # the user's own change since
            entry = {'file': file, 'format': _name(edit.format), 'keys': names,
                     'original': before, 'written': []}
            entries.append(entry)
        entry['written'] = [before, after] if entry['written'] else [after]
        touched.append((edit.path, entry, after))
        log.info(f'[{option.upper()}] {edit.path}: {_show(keys, before)} -> {_show(keys, after)}')
    originals.keep(config.key, entries)     # before the files: a crash loses nothing
    failure = None
    for path in dict.fromkeys(edit.path for edit, *_ in changes):
        try:
            files.write(path, texts[path])
        except OSError as e:
            if path == config.file:
                failure = e
            log.warning(f'[{option.upper()}] {config.key}: could not write {path}: {e}')
            continue
        for where, entry, after in touched:
            if where == path:
                entry['written'] = [after]
    originals.keep(config.key, entries)
    if failure:
        raise failure
    return CHANGED


def _name(form):
    return next(name for name, f in files.FORMATS.items() if f is form)


def restore(config, option, again=True):
    """Put back what apply() changed, where it is still as Ludo left it."""
    originals = _Originals(option)
    entries = originals.of(config.key)
    if not entries:
        return UNTOUCHED
    texts, raw, stuck, away = {}, {}, set(), set()
    for entry in entries:
        path, form = entry['file'], files.FORMATS[entry['format']]
        keys = [tuple(k) for k in entry['keys']]
        if path in stuck:
            continue
        try:
            if path not in raw:
                raw[path] = files.read(path)
            text = texts.get(path, raw[path])
            if [form.get(text, k) for k in keys] not in entry['written']:
                continue
            for key, value in zip(keys, entry['original']):
                text = form.put(text, key, value)
            texts[path] = text
            log.info(f'[{option.upper()}] {path}: back to {_show(keys, entry["original"])}')
        except FileNotFoundError:
            # Not even its folder: a card that isn't in, a folder moved away.
            if not Path(path).parent.is_dir():
                away.add(path)
            continue
        except (OSError, ValueError) as e:
            log.warning(f'[{option.upper()}] {config.key}: could not put {path} back: {e}')
            texts.pop(path, None)
            stuck.add(path)
    if texts and config.running():
        return RUNNING
    if again and _moved({path: raw[path] for path in texts}):
        return restore(config, option, again=False)         # it saved as it closed
    for path, text in texts.items():
        try:
            files.write(path, text)
        except OSError as e:
            log.warning(f'[{option.upper()}] {config.key}: could not put {path} back: {e}')
            stuck.add(path)
    originals.keep(config.key, [e for e in entries if e['file'] in stuck | away])
    if str(config.file) in stuck:
        return FAILED
    return RESTORED if set(texts) - stuck else UNTOUCHED
