"""The console language Ludo sets in the emulators' own settings.
`python3 engine/tests/test_emulator_config.py`.

The files are the emulators': what most checks here say is that one after a
change is the one before it plus that value, that "don't change" gives the
first one back, and that a launch only writes when something is off.
"""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

HOME = tempfile.mkdtemp(prefix='ludo-emulator-config-')
os.environ['HOME'] = HOME
for name in ('XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'LC_ALL', 'LC_MESSAGES', 'LANG', 'LANGUAGE'):
    os.environ.pop(name, None)

from romm_sync_engine import activity_log, emulator_saves, paths, sync_core  # noqa: E402
from romm_sync_engine.emulator_config import files  # noqa: E402
from romm_sync_engine.emulator_config.apply import _Originals, apply, restore  # noqa: E402
from romm_sync_engine.emulator_config.base import Edit  # noqa: E402
from romm_sync_engine.emulator_config import language as L  # noqa: E402
from romm_sync_engine.emulator_config import languages, registry  # noqa: E402
from romm_sync_engine.emulator_config.files import (  # noqa: E402
    CoreOptions, Json, LayoutError, QtIni, XmlAttribute, XmlTag, Yaml)
from romm_sync_engine.emulator_config.retroarch import CORES  # noqa: E402

# Not this machine's: another test, run beside this one, starts a process that
# passes for Eden's.
emulator_saves._pids_named = lambda _name: []

FAILURES = []


def check(name, got, want):
    ok = got == want
    print(f"{'ok  ' if ok else 'FAIL'} {name}: got={got!r} want={want!r}")
    if not ok:
        FAILURES.append(name)


# ── formats ─────────────────────────────────────────────────────────────────

RPCS3 = """Core:
  PPU Decoder: Recompiler (LLVM)
Net:
  Language: not this one
System:
  License Area: SCEA
  Language: English (US)
  Keyboard Type: English keyboard (US standard)
Miscellaneous:
  Automatically start games after boot: true
"""
EDEN = """[Data%20Storage]
nand_directory\\default=false

[System]
language_index\\default=true
language_index=1
region_index\\default=true
region_index=1
current_user=0

[UI]
language_index=9
"""
RYUJINX = '\ufeff{\n  "version": 70,\n  "system_language": "AmericanEnglish",\n' \
          '  "system_region": "USA",\n  "input_config": [\n    { "system_language": 1 }\n  ]\n}\n'
CEMU = """<?xml version="1.0" encoding="UTF-8"?>
<content>
    <logflag>0</logflag>
    <console_language>1</console_language>
    <Account>
        <PersistentId>2147483649</PersistentId>
    </Account>
</content>
"""
VITA_GAME = '<?xml version="1.0"?>\n<config>\n\t<core modules-mode="0" />\n' \
            '\t<system pstv-mode="false" sys-lang="1" sys-date-format="2" />\n</config>\n'


def formats():
    for name, form, text, key, was, new in (
            ('yaml', Yaml, RPCS3, ('System', 'Language'), 'English (US)', 'French'),
            ('qt ini', QtIni, EDEN, ('System', 'language_index'), '1', '2'),
            ('json', Json, RYUJINX, ('system_language',), 'AmericanEnglish', 'French'),
            ('json, nested', Json, '{"a": {"b": 1}, "General": {"x": "}", "console_language": 1}}',
             ('General', 'console_language'), 1, 2),
            ('xml', XmlTag, CEMU, ('content', 'console_language'), '1', '2'),
            ('xml attribute', XmlAttribute, VITA_GAME, ('system', 'sys-lang'), '1', '2'),
            ('core options', CoreOptions, 'a = "1"\r\nab = "2"\r\n', ('ab',), '2', 'French')):
        check(f'{name}: read', form.get(text, key), was)
        after = form.put(text, key, new)
        check(f'{name}: changed', form.get(after, key), new)
        lines = [(a, b) for a, b in zip(text.splitlines(), after.splitlines()) if a != b]
        check(f'{name}: one line differs', (len(lines), after.count('\n'), after.count('\r')),
              (1, text.count('\n'), text.count('\r')))
        check(f'{name}: and back', form.put(after, key, was), text)

    for name, form, text, key, value in (
            ('yaml section', Yaml, 'System:\n  A: b\nNet:\n  C: d\n', ('System', 'Language'), 'French'),
            ('yaml document', Yaml, '---\ninitial-setup: true\n...\n', ('sys-lang',), '2'),
            ('qt ini', QtIni, '[System]\na=1\n[UI]\n', ('System', 'language_index'), '2'),
            ('xml', XmlTag, '<content>\n    <a>1</a>\n</content>\n', ('content', 'console_language'), '2'),
            ('core options', CoreOptions, 'a = "1"\n', ('b',), 'French'),
            ('core options, empty', CoreOptions, '', ('b',), 'French')):
        check(f'{name}: not there', form.get(text, key), None)
        after = form.put(text, key, value)
        check(f'{name}: added', form.get(after, key), value)
        check(f'{name}: taken out', form.put(after, key, None), text)
    for name, text, want in (
            ('four spaces', 'System:\n    A: b\n', 'System:\n    L: x\n    A: b\n'),
            ('a comment first', 'System: # one\n# two\n  A: b\n', 'System: # one\n  L: x\n# two\n  A: b\n'),
            ('a comment in between', 'System:\n  A: b\n# two\n  L: y # three\n', 'System:\n  A: b\n# two\n  L: x\n'),
            ('the same name further in', 'System:\n  A:\n    L: y\n  B: c\n', 'System:\n  L: x\n  A:\n    L: y\n  B: c\n')):
        check(f'yaml, {name}', Yaml.put(text, ('System', 'L'), 'x'), want)
    check('xml: not one in a comment', XmlTag.get('<content><!-- <a>1</a> --><a>2</a></content>', ('content', 'a')), '2')
    check('yaml: added inside its section', Yaml.put('System:\n  A: b\nNet:\n', ('System', 'L'), 'x'),
          'System:\n  L: x\n  A: b\nNet:\n')
    for text in ('{}', '{"a": 1}', '{"General": {}}', '{"General": {"a": [1, 2]}, "b": 2}'):
        key = ('General', 'console_language')
        after = Json.put(text, key, 2)
        check(f'json {text}: added', json.loads(after)['General']['console_language'], 2)
        back = json.loads(Json.put(after, key, None))
        back = back if 'General' in text else {k: v for k, v in back.items() if k != 'General'}
        check(f'json {text}: taken out', back, json.loads(text))

    for name, act in (
            ('yaml without the section', lambda: Yaml.put('Net:\n', ('System', 'L'), 'x')),
            ('ini without the section', lambda: QtIni.put('[UI]\n', ('System', 'a'), '1')),
            ('xml without the root', lambda: XmlTag.put('<other/>', ('content', 'a'), '1')),
            ('an attribute that is not there', lambda: XmlAttribute.put('<system a="1"/>', ('system', 'sys-lang'), '1')),
            ('broken json', lambda: Json.put('{"a": ', ('b',), 1)),
            ('json that is a list', lambda: Json.get('[1]', ('b',)))):
        try:
            act()
            check(f'{name} is refused', 'written', 'refused')
        except LayoutError:
            check(f'{name} is refused', 'refused', 'refused')


# ── languages ───────────────────────────────────────────────────────────────

def system_language():
    home = Path(tempfile.mkdtemp(dir=HOME))
    (home / '.config').mkdir()
    (home / '.config/plasma-localerc').write_text('[Formats]\nLANG=de_DE.UTF-8\n')
    (home / '.steam').mkdir()
    (home / '.steam/registry.vdf').write_text('"Registry"\n{\n\t"language"\t\t"french"\n}\n')
    check('the desktop setting', languages.system_language(home), 'de')
    os.environ['LANG'] = 'C.UTF-8'
    check('LANG=C says nothing', languages.system_language(home), 'de')
    os.environ['LANG'] = 'nb_NO.UTF-8'
    check('the environment first', languages.system_language(home), 'no')
    os.environ['LANGUAGE'] = 'en_US:en'
    check('an English interface with other formats', languages.system_language(home), 'en')
    del os.environ['LANGUAGE']
    languages.follow_steam(True)
    check('in Steam, its language', languages.system_language(home), 'fr')
    languages.follow_steam(False)
    os.environ['LANG'] = 'fr_FR.UTF-8'
    check('every language has its name and the UI knows it',
          (set(languages.CODES), set(languages.NAMES)), (set(sync_core.LANGUAGE_NAMES),) * 2)


# ── the emulators ───────────────────────────────────────────────────────────

class RetroArch:
    """A RetroArch with every core of the table, and what the test installs."""

    def __init__(self, settings):
        self.settings = settings
        self.retroarch_executable = 'flatpak:org.libretro.RetroArch'
        self.folder = Path(HOME) / 'retroarch'
        self.standalones = {}
        self.open = False

    def get_available_cores(self):
        return {core: f'/cores/{core}_libretro.so' for core in (*CORES, 'snes9x')}

    def all_core_option_files(self, name):
        own = self.folder / 'config' / name / f'{name}.opt'
        shared = self.folder / 'retroarch-core-options.cfg'
        return (own, own if own.is_file() else shared,
                sorted(p for p in own.parent.glob('*.opt') if p != own))

    def emulator_process_running(self):
        return self.open

    def standalone_emulators_status(self):
        return [{'key': k, 'installed': True, 'executable': exe}
                for k, exe in self.standalones.items()]

    def standalone_emulator_status(self, _name, slug):
        key = {'ps3': 'rpcs3', 'switch': 'eden'}.get(slug)
        exe = self.standalones.get(key)
        return {'key': key, 'installed': True, 'executable': exe} if exe else {}


def put(path, text):
    path = Path(HOME) / path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='')
    return path


def choose(lang, emulator, choice):
    return lang.choose(emulator, choice)['results']


def statuses(results):
    return {r['key']: r['status'] for r in results}


def tree(*paths):
    return {str(p): p.read_bytes() for p in paths}


# What runs the user's games, unless a check says otherwise.
USED = {**{key: key.title() for key in ('rpcs3', 'eden', 'ryujinx', 'cemu', 'shadps4', 'xenia')},
        **{f'core_{core}': core for core in CORES}}


def service():
    settings = sync_core.SettingsManager()
    ra = RetroArch(settings)
    lang = L.EmulatorLanguage(ra, settings, USED)
    app = '.var/app'
    ra.standalones = {
        'rpcs3': 'flatpak:net.rpcs3.RPCS3', 'eden': 'flatpak:dev.eden_emu.eden',
        'ryujinx': 'flatpak:app.ryujinx.Ryujinx', 'cemu': 'flatpak:info.cemu.Cemu',
        'shadps4': 'flatpak:net.shadps4.shadPS4', 'xenia': '/opt/xenia/xenia_canary',
    }
    rpcs3 = put(f'{app}/net.rpcs3.RPCS3/config/rpcs3/config.yml', RPCS3)
    game = put(f'{app}/net.rpcs3.RPCS3/config/rpcs3/custom_configs/config_BLES1.yml', RPCS3)
    bare = put(f'{app}/net.rpcs3.RPCS3/config/rpcs3/custom_configs/config_BLES2.yml', 'System:\n  A: b\n')
    eden = put(f'{app}/dev.eden_emu.eden/config/eden/qt-config.ini', EDEN)
    follows = put(f'{app}/dev.eden_emu.eden/config/eden/custom/0100.ini',
                  '[System]\nlanguage_index\\use_global=true\nlanguage_index=1\n')
    own = put(f'{app}/dev.eden_emu.eden/config/eden/custom/0200.ini',
              '[System]\nlanguage_index\\use_global=false\nlanguage_index=1\n')
    ryujinx = put(f'{app}/app.ryujinx.Ryujinx/config/Ryujinx/Config.json', RYUJINX)
    cemu = put(f'{app}/info.cemu.Cemu/config/Cemu/settings.xml', CEMU)
    put('retroarch/retroarch-core-options.cfg', 'mgba_x = "1"\nrpcs3_license_area = "usa"\n')
    opt = Path(HOME) / 'retroarch/config/RPCS3/RPCS3.opt'
    vmu = put('retroarch/config/Flycast/Sonic.opt', 'reicast_per_content_vmus = "All VMUs"\n')
    all_files = (rpcs3, game, bare, eden, follows, own, ryujinx, cemu, vmu)
    before = tree(*all_files)

    said = lang.describe()
    check('nothing is asked at first', (said['choice'], said['system']), ('off', 'fr'))
    check('emulators with nothing to set are told apart', said['others'],
          [{'key': 'xenia', 'name': 'Xenia'}])
    check('...from the rest', [e['key'] for e in said['emulators'] if e['key'] in ('xenia', 'core_snes9x')], [])
    check('the language each is in', {e['key']: e['language'] for e in said['emulators']
                                      if not e['key'].startswith('core_')},
          {'rpcs3': 'en', 'eden': 'en', 'ryujinx': 'en', 'cemu': 'en', 'shadps4': ''})
    check('a launch with nothing asked', lang.check(['x', '-L', '/c/rpcs3_libretro.so', 'g'], 'PS3', 'ps3'),
          None)
    check('...writes nothing', (tree(*all_files), opt.exists()), (before, False))

    got = statuses(choose(lang, 'default', 'system'))
    check('all of them', {k: v for k, v in got.items() if not k.startswith('core_')},
          {'rpcs3': 'changed', 'eden': 'changed', 'ryujinx': 'changed', 'cemu': 'changed',
           'shadps4': 'no-config'})
    check('every core', {v for k, v in got.items() if k.startswith('core_')}, {'changed'})
    check('RPCS3', rpcs3.read_text(), RPCS3.replace('SCEA', 'SCEE').replace('Language: English (US)', 'Language: French'))
    check('a game with its own language', game.read_text(), rpcs3.read_text())
    check('a game without one', bare.read_bytes(), before[str(bare)])
    check('Eden', eden.read_text(), EDEN.replace('default=true', 'default=false')
          .replace('language_index=1', 'language_index=2').replace('region_index=1', 'region_index=2'))
    check('an Eden game that follows Eden', follows.read_bytes(), before[str(follows)])
    check('an Eden game that does not: Eden ignores a value without its mark',
          ('language_index=2' in own.read_text(), 'language_index\\default=false' in own.read_text()), (True, True))
    check('Ryujinx', ryujinx.read_text(), RYUJINX.replace('AmericanEnglish', 'French').replace('USA', 'Europe'))
    check('Cemu', cemu.read_text(), CEMU.replace('<console_language>1', '<console_language>2'))
    check("a core's file starts from the shared one", sorted(opt.read_text().split('\n')),
          ['', 'mgba_x = "1"', 'rpcs3_language = "french"', 'rpcs3_license_area = "eu"'])
    check("a game's options, which RetroArch reads alone", sorted(vmu.read_text().split('\n')),
          ['', 'reicast_language = "French"', 'reicast_per_content_vmus = "All VMUs"'])
    check('shadPS4 was never opened', (Path(HOME) / app / 'net.shadps4.shadPS4').exists(), False)
    check('no leftovers', [p for p in Path(HOME).rglob('*.ludo-part')], [])

    check('again', set(statuses(choose(lang, 'default', 'fr')).values()), {'already', 'no-config'})

    # Changed outside Ludo: put right by the next launch, and only then.
    rpcs3.write_text(rpcs3.read_text().replace('French', 'German'))
    check('a launch corrects it', lang.check(['rpcs3', 'game'], 'PlayStation 3', 'ps3'), 'changed')
    check('...', 'Language: French' in rpcs3.read_text(), True)
    stamp = rpcs3.stat().st_mtime_ns
    check('the next has nothing to do', lang.check(['rpcs3', 'game'], 'PlayStation 3', 'ps3'), 'already')
    check('...', rpcs3.stat().st_mtime_ns, stamp)
    check('a core with no language', lang.check(['x', '-L', '/c/snes9x_libretro.so', 'g'], 'SNES', 'snes'), None)

    # One of them on its own.
    check('Cemu alone', statuses(choose(lang, 'cemu', 'de')), {'cemu': 'changed'})
    check('...keeps its own', 'cemu' in statuses(choose(lang, 'default', 'fr')), False)
    check('a language it lacks', statuses(choose(lang, 'cemu', 'sv')), {'cemu': 'unsupported'})
    check('...leaves it as it was', cemu.read_text(), CEMU)
    check('Cemu like the others again', statuses(choose(lang, 'cemu', '')), {'cemu': 'changed'})

    # English keeps a European or American console, and a variant.
    lang.choose('rpcs3', 'en')
    check('English keeps the region', re.findall(r'(?:Area|Language): (S\w+|English \(\w+\))$', rpcs3.read_text(), re.M),
          ['SCEE', 'English (US)'])
    rpcs3.write_text(rpcs3.read_text().replace('English (US)', 'English (UK)'))
    check('British English is English', statuses(choose(lang, 'rpcs3', 'en')), {'rpcs3': 'already'})
    rpcs3.write_text(rpcs3.read_text().replace('English (UK)', 'English (US)'))
    lang.choose('rpcs3', '')

    ra.open = True
    check('RetroArch is open', statuses(choose(lang, 'core_ppsspp', 'de')), {'core_ppsspp': 'running'})
    ra.open = False
    check('...the launch does it', lang.check(['x', '-L', '/c/ppsspp_libretro.so', 'g'], 'PSP', 'psp'), 'changed')
    lang.choose('core_ppsspp', '')

    # A file that is not what it should be.
    good = ryujinx.read_bytes()
    ryujinx.write_text('{"system_language": ')
    check('a broken file', statuses(choose(lang, 'ryujinx', 'de')), {'ryujinx': 'failed'})
    check('...is left alone', ryujinx.read_text(), '{"system_language": ')
    ryujinx.write_bytes(good)
    lang.choose('ryujinx', '')
    game_config = put(f'{app}/app.ryujinx.Ryujinx/config/Ryujinx/games/0100/Config.json', '{')
    check("a game's broken file does not stop the rest", statuses(choose(lang, 'ryujinx', 'de')),
          {'ryujinx': 'changed'})
    lang.choose('ryujinx', '')
    game_config.unlink()

    # Back to how it all was, but for what the user changed since.
    eden.write_text(eden.read_text().replace('[System]\n', '[System]\nother=1\n')
                    .replace('region_index=2', 'region_index=3'))
    got = choose(lang, 'default', 'off')
    check('put back', {k: v for k, v in statuses(got).items() if not k.startswith('core_')},
          {'rpcs3': 'restored', 'eden': 'restored', 'ryujinx': 'restored', 'cemu': 'restored',
           'shadps4': 'untouched'})
    after = tree(*all_files)
    check('...but for the change made since', after.pop(str(eden)).decode(),
          EDEN.replace('[System]\n', '[System]\nother=1\n').replace('region_index\\default=true\nregion_index=1', 'region_index\\default=false\nregion_index=3'))
    before.pop(str(eden))
    # RPCS3 was switched to German by hand meanwhile: that is what it had last.
    after[str(rpcs3)] = after[str(rpcs3)].replace(b'German', b'English (US)')
    check('...every file as it was', after, before)
    check('nothing left to put back', set(statuses(choose(lang, 'default', 'off')).values()), {'untouched'})

    for emulator, choice in (('default', ''), ('default', 'xx'), ('nope', 'fr'), ('DEFAULT', 'fr')):
        try:
            lang.choose(emulator, choice)
            check(f'{emulator}={choice} is refused', 'saved', 'refused')
        except ValueError:
            check(f'{emulator}={choice} is refused', 'refused', 'refused')

    rows = activity_log.get_recent()
    check('Recent Activity says so', {r['kind'] for r in rows} >= {'emulator_config', 'error'}, True)
    row = next(r for r in rows if r.get('title_key') == 'engine.activity.emulatorLanguageRestored')
    check('...with the emulators', 'RPCS3' in row['detail'], True)


def regions():
    """The region goes with the language, unless an emulator has its own."""
    settings = sync_core.SettingsManager()
    ra = RetroArch(settings)
    lang = L.EmulatorLanguage(ra, settings)
    ra.retroarch_executable = None
    ra.standalones = {'rpcs3': 'flatpak:net.rpcs3.RPCS3', 'cemu': 'flatpak:info.cemu.Cemu'}
    folder = '.var/app/net.rpcs3.RPCS3/config/rpcs3'
    own = put(f'{folder}/config.yml', RPCS3)
    for old in (Path(HOME) / folder / 'custom_configs').glob('*'):
        old.unlink()

    def region(code):
        return statuses(lang.choose_region('rpcs3', code)['results'])

    def now():
        said = next(e for e in lang.describe()['emulators'] if e['key'] == 'rpcs3')
        return said['language'], said['region'], said['region_choice'], said['region_auto']

    check('nothing asked', now(), ('en', 'us', '', ''))
    check('a region alone', (region('jp'), own.read_text()), ({'rpcs3': 'changed'}, RPCS3.replace('SCEA', 'SCEJ')))
    choose(lang, 'rpcs3', 'fr')
    check('a language leaves it', now(), ('fr', 'jp', 'jp', 'eu'))
    own.write_text(own.read_text().replace('SCEJ', 'SCEK'))
    check('a launch puts it right', (lang.check(['rpcs3', 'g'], 'PlayStation 3', 'ps3'), now()[1]), ('changed', 'jp'))
    check('the one of the language again', (region(''), now()), ({'rpcs3': 'changed'}, ('fr', 'eu', '', 'eu')))
    check('...already', region('eu'), {'rpcs3': 'already'})
    region('')
    choose(lang, 'rpcs3', 'off')
    choose(lang, 'rpcs3', '')
    # SCEK was put there by hand meanwhile: that is what it had last.
    check('all put back', own.read_text(), RPCS3.replace('SCEA', 'SCEK'))
    check('...nothing left to do at a launch', lang.check(['rpcs3', 'g'], 'PlayStation 3', 'ps3'), None)
    for emulator, code in (('rpcs3', 'au'), ('rpcs3', 'xx'), ('cemu', 'eu'), ('default', 'eu'), ('nope', 'eu')):
        try:
            lang.choose_region(emulator, code)
            check(f'region {emulator}={code} is refused', 'saved', 'refused')
        except ValueError:
            check(f'region {emulator}={code} is refused', 'refused', 'refused')
    check('Recent Activity says so', 'engine.activity.emulatorRegion'
          in [r.get('title_key') for r in activity_log.get_recent()], True)


def a_games_own():
    """A game with another language or region than the emulator needs it: some
    start only with theirs."""
    settings = sync_core.SettingsManager()
    ra = RetroArch(settings)
    lang = L.EmulatorLanguage(ra, settings)
    ra.retroarch_executable = None
    ra.standalones = {'rpcs3': 'flatpak:net.rpcs3.RPCS3'}
    folder = '.var/app/net.rpcs3.RPCS3/config/rpcs3'
    own = put(f'{folder}/config.yml', RPCS3)
    same = put(f'{folder}/custom_configs/config_A.yml', RPCS3)
    japanese = RPCS3.replace('SCEA', 'SCEJ').replace('English (US)', 'Japanese')
    needs = put(f'{folder}/custom_configs/config_B.yml', japanese)
    choose(lang, 'rpcs3', 'fr')
    french = RPCS3.replace('SCEA', 'SCEE').replace('English (US)', 'French')
    check('a game that repeats the emulator follows it', (own.read_text(), same.read_text()), (french, french))
    check('one with its own keeps it', needs.read_text(), japanese)
    same.write_text(japanese)
    check('so does one given its own since', (lang.check(['rpcs3', 'g'], 'PlayStation 3', 'ps3'),
                                              same.read_text()), ('already', japanese))
    new = put(f'{folder}/custom_configs/config_C.yml', french)      # RPCS3 copies its settings
    choose(lang, 'rpcs3', 'de')
    check('one made since follows too', new.read_text(), own.read_text())
    choose(lang, 'rpcs3', 'off')
    check('put back', (own.read_text(), needs.read_text(), same.read_text()), (RPCS3, japanese, japanese))
    choose(lang, 'rpcs3', '')
    for file in (same, needs, new):
        file.unlink()

    # Closed between the reading and the writing: what it saved stays.
    config = registry.installed(ra)[0]
    def closing():
        if 'PPU Threads' not in own.read_text():
            own.write_text(own.read_text().replace('Core:\n', 'Core:\n  PPU Threads: 4\n'))
        return False
    config.running = closing
    check('it saved as it closed', (apply(config, 'language', config.edits(config.language_at, ('French',))),
                                    'PPU Threads' in own.read_text(), 'Language: French' in own.read_text()),
          ('changed', True, True))
    own.write_text(own.read_text().replace('  PPU Threads: 4\n', ''))
    check('...as well when it is put back', (restore(config, 'language'), 'PPU Threads' in own.read_text(),
                                            'English (US)' in own.read_text()), ('restored', True, True))


def in_use():
    """The choice for all is for the emulators in use; the others get it once
    they are."""
    settings = sync_core.SettingsManager()
    ra = RetroArch(settings)
    ra.retroarch_executable = None
    ra.standalones = {'rpcs3': 'flatpak:net.rpcs3.RPCS3', 'cemu': 'flatpak:info.cemu.Cemu'}
    own = put('.var/app/net.rpcs3.RPCS3/config/rpcs3/config.yml', RPCS3)
    cemu = put('.var/app/info.cemu.Cemu/config/Cemu/settings.xml', CEMU)
    ps3 = L.EmulatorLanguage(ra, settings, {'rpcs3': 'RPCS3'})
    both = L.EmulatorLanguage(ra, settings, {'rpcs3': 'RPCS3', 'cemu': 'Cemu'})
    wiiu = L.EmulatorLanguage(ra, settings, {'cemu': 'Cemu'})

    check('nothing chosen, nothing settled', both.settle(), {})
    check('only the one in use', statuses(choose(ps3, 'default', 'fr')), {'rpcs3': 'changed'})
    check('...', cemu.read_text(), CEMU)
    check('...is said to be', {e['key']: e['used'] for e in ps3.describe()['emulators']}, {'rpcs3': True, 'cemu': False})
    check('one more in use', both.settle(), {'rpcs3': 'already', 'cemu': 'changed'})
    check('...', '<console_language>2' in cemu.read_text(), True)
    row = activity_log.get_recent()[0]
    check('...in Recent Activity', (row['title_key'], row['detail']), ('engine.activity.emulatorLanguage', 'Cemu'))
    count = len(activity_log.get_recent())
    check('settled again', (both.settle(), len(activity_log.get_recent())), ({'rpcs3': 'already', 'cemu': 'already'}, count))
    check('one no longer in use is put back with the others, unsaid',
          (statuses(choose(wiiu, 'default', 'off')), own.read_text(), cemu.read_text()), ({'cemu': 'restored'}, RPCS3, CEMU))


def left_open():
    """Open when it was to be put back, and not in use since."""
    settings = sync_core.SettingsManager()
    ra = RetroArch(settings)
    ra.retroarch_executable = None
    ra.standalones = {'cemu': 'flatpak:info.cemu.Cemu'}
    cemu = put('.var/app/info.cemu.Cemu/config/Cemu/settings.xml', CEMU)
    choose(L.EmulatorLanguage(ra, settings, USED), 'default', 'fr')
    emulator_saves._pids_named = lambda _name: [1]
    check('open', statuses(choose(L.EmulatorLanguage(ra, settings, USED), 'default', 'off')), {'cemu': 'running'})
    emulator_saves._pids_named = lambda _name: []
    lang = L.EmulatorLanguage(ra, settings)
    check('put back all the same', (lang.settle(), cemu.read_text(), lang.in_use()), ({'cemu': 'restored'}, CEMU, False))


def trouble():
    """What goes wrong on a disk: nothing of the user's may be lost for it."""
    settings = sync_core.SettingsManager()
    ra = RetroArch(settings)
    lang = L.EmulatorLanguage(ra, settings)
    ra.retroarch_executable = None
    ra.standalones = {'ryujinx': 'flatpak:app.ryujinx.Ryujinx', 'eden': 'flatpak:dev.eden_emu.eden'}
    base = '.var/app/app.ryujinx.Ryujinx/config/Ryujinx'
    own = put(f'{base}/Config.json', RYUJINX)
    eden = put('.var/app/dev.eden_emu.eden/config/eden/qt-config.ini', EDEN)
    record = Path(HOME) / '.config' / paths.app_id() / 'emulator_config.json'
    real = files.write

    def full(path, text):
        if Path(path) == own:
            raise OSError(28, 'No space left on device')
        real(path, text)

    choose(lang, 'ryujinx', 'fr')
    files.write = full
    check('a full disk', statuses(choose(lang, 'ryujinx', 'de')), {'ryujinx': 'failed'})
    files.write = real
    check('...the original is still known', (statuses(choose(lang, 'ryujinx', 'off')), own.read_text()),
          ({'ryujinx': 'restored'}, RYUJINX))
    choose(lang, 'ryujinx', 'fr')
    files.write = full
    choose(lang, 'ryujinx', 'de')
    files.write = real
    check('...and after trying again', statuses(choose(lang, 'ryujinx', 'de')), {'ryujinx': 'changed'})
    choose(lang, 'ryujinx', 'off')
    check('...', own.read_text(), RYUJINX)

    game = put(f'{base}/games/0100/Config.json', RYUJINX)
    choose(lang, 'ryujinx', 'fr')
    french = game.read_text()
    game.write_text('{')
    check("a game's broken file does not hold the rest", statuses(choose(lang, 'ryujinx', 'off')), {'ryujinx': 'restored'})
    check('...', own.read_text(), RYUJINX)
    game.write_text(french, newline='')
    lang.check(['ryujinx'], 'Nintendo Switch', 'switch')
    choose(lang, 'ryujinx', 'off')
    check('...and is put back once it can be', game.read_text(), RYUJINX)

    own.chmod(0o444)
    check('a file its user locked', statuses(choose(lang, 'ryujinx', 'fr')), {'ryujinx': 'failed'})
    check('...', own.read_text(), RYUJINX)
    own.chmod(0o644)
    choose(lang, 'ryujinx', 'off')

    # Eden marks a value that is its default, when it saves its settings.
    def eden_saves():
        eden.write_text(re.sub(r'(\w+_index)\\default=\w+\n\1=1\n', r'\1\\default=true\n\1=1\n', eden.read_text()))
    french = EDEN.replace('default=true', 'default=false').replace('_index=1', '_index=2')
    eden.write_text(french)
    choose(lang, 'eden', 'en')
    eden_saves()
    check('English in Eden, once Eden has saved it', lang.check(['eden'], 'Nintendo Switch', 'switch'), 'already')
    check('...is put back too', (statuses(choose(lang, 'eden', 'off')), eden.read_text()), ({'eden': 'restored'}, french))
    eden.write_text(EDEN)
    check('...and is left alone when it was so', statuses(choose(lang, 'eden', 'en')), {'eden': 'already'})
    choose(lang, 'eden', 'off')

    # A card that isn't in.
    choose(lang, 'eden', 'fr')
    moved = eden.parent.with_name('moved')
    eden.parent.rename(moved)
    choose(lang, 'eden', 'off')
    moved.rename(eden.parent)
    check('put back once the folder is', (statuses(choose(lang, 'eden', 'off')), eden.read_text()), ({'eden': 'restored'}, EDEN))

    # The desktop app and the plugin, both open.
    first, second = _Originals('x'), _Originals('x')
    first.keep('a', [{'file': 'a'}])
    second.keep('b', [{'file': 'b'}])
    check("one does not lose the other's", _Originals('x').emulators(), {'a', 'b'})
    behind = settings.config_file.read_text()
    settings.config_file.write_text(re.sub(r'(?m)^eden = .*$', 'eden = de', behind))
    os.utime(settings.config_file, ns=(1, 1))
    check('a choice made in the other', lang.choice('eden') and (lang.in_use(), lang.choice('eden')), (True, 'de'))
    choose(lang, 'eden', 'off')

    # Picked in Eden since: its mark must not be taken back alone.
    choose(lang, 'eden', 'fr')
    mine = eden.read_text().replace('language_index=2', 'language_index=3')
    eden.write_text(mine)
    choose(lang, 'eden', 'off')
    check('a language picked in Eden stays', re.findall(r'^language_index.*', eden.read_text(), re.M)[:2],
          ['language_index\\default=false', 'language_index=3'])
    eden.write_text(EDEN)

    for text in ('nonsense', '"abc"', '[1]', '{"language": 3}', '{"language": {"ryujinx": null}}',
                 '{"language": {"ryujinx": [{"file": 1}, "x", {}]}}'):
        record.write_text(text)
        check(f'a record that says {text}', (statuses(choose(lang, 'ryujinx', 'fr')), statuses(choose(lang, 'ryujinx', 'off'))),
              ({'ryujinx': 'changed'}, {'ryujinx': 'restored'}))
    own.write_text('[' * 100000)
    check('a file that is too deep', statuses(choose(lang, 'ryujinx', 'fr')), {'ryujinx': 'failed'})
    check('...does not hide the others', len(lang.describe()['emulators']), 2)
    own.write_text(RYUJINX, newline='')
    choose(lang, 'ryujinx', 'off')

    # Another option of the same emulator, one day.
    config = next(c for c in registry.installed(ra) if c.key == 'ryujinx')
    choose(lang, 'ryujinx', 'fr')
    apply(config, 'version', [Edit(own, Json, ('version',), (71,))])
    choose(lang, 'ryujinx', 'off')
    check('one option put back leaves the other', own.read_text(), RYUJINX.replace('70', '71'))
    check('...which has its own', (restore(config, 'version'), own.read_text()), ('restored', RYUJINX))


def safe_writes():
    """A crash leaves the old file or the new one, never half of one."""
    folder = Path(tempfile.mkdtemp(dir=HOME))
    real = folder / 'real.cfg'
    real.write_text('old')
    real.chmod(0o600)
    link = folder / 'link.cfg'
    link.symlink_to(real)
    files.write(link, 'new')
    check('a link stays one, with its file\'s rights',
          (link.is_symlink(), real.read_text(), real.stat().st_mode & 0o777), (True, 'new', 0o600))
    replace, seen = files.os.replace, []

    def crash(src, dst):
        seen.append((real.read_text(), Path(src).read_text()))
        raise OSError('stopped')
    files.os.replace = crash
    try:
        files.write(real, 'newer')
    except OSError:
        pass
    finally:
        files.os.replace = replace
    check('stopped before the swap', (seen, real.read_text(), len(list(folder.iterdir()))),
          ([('new', 'newer')], 'new', 2))


def option_files():
    """The files the real RetroArchInterface names."""
    ra = sync_core.RetroArchInterface.__new__(sync_core.RetroArchInterface)
    folder = Path(tempfile.mkdtemp(dir=HOME))
    shared = folder / 'retroarch-core-options.cfg'
    core = folder / 'config/PPSSPP'
    core.mkdir(parents=True)
    ra.find_retroarch_config_dir = lambda: folder
    ra.get_retroarch_config_setting = lambda *_: 'false'
    own = core / 'PPSSPP.opt'
    check('a core without its file', ra.all_core_option_files('PPSSPP'), (own, shared, []))
    for path in (own, core / 'A game.opt', core / 'PPSSPP.cfg'):
        path.write_text('')
    check('with it, and a game', ra.all_core_option_files('PPSSPP'), (own, own, [core / 'A game.opt']))
    ra.get_retroarch_config_setting = lambda *_: 'true'
    check('one file for every core', ra.all_core_option_files('PPSSPP')[0], shared)
    ra.find_retroarch_config_dir = ra._unconfigured_tree = lambda: None
    check('no RetroArch folder', ra.all_core_option_files('PPSSPP'), None)


def tables():
    """Every emulator's own values, against the mistakes a table invites."""
    settings = sync_core.SettingsManager()
    ra = RetroArch(settings)
    retrodeck = 'flatpak:net.retrodeck.retrodeck'
    ra.standalones = {'rpcs3': retrodeck, 'eden': '/apps/eden.AppImage', 'ryujinx': '/apps/ryujinx.AppImage',
                      'cemu': retrodeck, 'shadps4': 'flatpak:net.shadps4.shadPS4', 'vita3k': retrodeck}
    configs = registry.installed(ra)
    check('all here', len(configs), len(CORES) + 6)
    for config in configs:
        codes = set(config.languages)
        values = [v for vs in config.languages.values() for v in vs]
        check(f'{config.key}: known codes, no value twice',
              (codes <= set(languages.CODES), len(values) == len(set(values))), (True, True))
        for code in codes:
            if config.regions and not config.regions_for(code):
                check(f'{config.key} {code}: a region', 'none', 'one')
        for at, table in ((config.language_at, config.languages), (config.region_at, config.regions)):
            for code, values in table.items():
                if not (isinstance(values, tuple) and values and all(isinstance(v, (str, int)) for v in values)):
                    check(f'{config.key} {code}: values', values, 'a tuple')
                if config.edits(at, values)[0].path != config.file:
                    check(f'{config.key} {code}: its own file first', 'no', 'yes')
        check(f'{config.key}: known regions', set(config.regions) <= set(languages.REGIONS), True)
    where = {c.key: str(c.edits(c.language_at, c.languages['fr'])[0].path) for c in configs}
    own = f'{HOME}/.var/app/net.retrodeck.retrodeck/config'
    check("RetroDECK's own", [where[k] for k in ('rpcs3', 'cemu', 'vita3k')],
          [f'{own}/rpcs3/config.yml', f'{own}/Cemu/settings.xml', f'{own}/Vita3K/config.yml'])
    check('an AppImage', where['eden'], f'{HOME}/.config/eden/qt-config.ini')


def launch():
    """build_launch_command asks for the check, and never fails for it."""
    ra = sync_core.RetroArchInterface.__new__(sync_core.RetroArchInterface)
    ra.settings = sync_core.SettingsManager()
    ra._resolve_launch_command = lambda *a, **k: (['x', '-L', '/c/rpcs3_libretro.so', 'g'], None)
    asked = []
    real = sync_core.EmulatorLanguage.check
    sync_core.EmulatorLanguage.check = lambda self, *a: asked.append(a)
    try:
        ra.build_launch_command('g', 'PlayStation 3', platform_slug='ps3')
        check('checked', asked, [(['x', '-L', '/c/rpcs3_libretro.so', 'g'], 'PlayStation 3', 'ps3')])
    finally:
        sync_core.EmulatorLanguage.check = real
    ra.settings = None
    check('no settings, still a command', ra.build_launch_command('g')[1], None)
    ra._resolve_launch_command = lambda *a, **k: (None, 'no core')
    check('an error stays one', ra.build_launch_command('g'), (None, 'no core'))


def main():
    formats()
    system_language()
    service()
    regions()
    a_games_own()
    in_use()
    left_open()
    trouble()
    tables()
    option_files()
    safe_writes()
    launch()
    print(f"\n{'all passed' if not FAILURES else f'{len(FAILURES)} FAILED: {FAILURES}'}")
    return 1 if FAILURES else 0


if __name__ == '__main__':
    sys.exit(main())
