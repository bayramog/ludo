"""Read-only RetroArch directory resolution and recoverable artifact writes."""

import os
import re
from pathlib import Path
from .installations import Capability
from .save_adapters import FileSaveAdapter, _is_link, portable_member, replace_artifacts
from .save_channels import state_suffix


# Source observations, not installed binary versions or cross-OS compatibility.
# See docs/windows/retroarch-core-evidence.md and status/CORE-*.md.
CORE_INFO_REVISION = 'eac3a2784d428444aa2bd472039b5c5540141af1'
CORE_EVIDENCE = {
    '81': {'systems': ('zx81',), 'savestate': 'true', 'libretro_saves': 'false'},
    'DoubleCherryGB': {
        'systems': ('gb', 'gb2players', 'gbc', 'gbc2players'),
        'unresolved_members': ('gb2players', 'gbc2players'),
        'savestate': 'true', 'libretro_saves': 'true',
    },
    'a5200': {'systems': ('atari5200',), 'savestate': 'true', 'libretro_saves': None},
    'amiarcadia': {
        'systems': ('arcadia', 'vc4000'), 'savestate': 'true', 'libretro_saves': None,
    },
    'amiberry': {
        'systems': ('amiga1200', 'amiga4000', 'amiga500', 'amigacd32', 'amigacdtv'),
        'savestate': 'true', 'libretro_saves': None,
    },
    'applewin': {'systems': ('apple2',), 'savestate': 'true', 'libretro_saves': 'true'},
    'ardens': {
        'systems': ('arduboy',), 'savestate': 'true', 'libretro_saves': None,
        'save_refusal': 'Ardens uses ardens_<game_hash>.save for EEPROM/FX data; '
                        'the runtime game hash and container ownership are unproven',
    },
    'arduous': {
        'systems': ('arduboy',), 'savestate': 'true', 'libretro_saves': None,
        'core_info_savestate': 'false',
        'state_source': 'https://github.com/libretro/arduous/blob/'
                        '831b83e67ad46e8c86b8165649ff81bc6fc6c157/src/arduous/arduous.cpp',
        'save_formats': {'arduboy': {'battery': 'srm'}},
    },
    'atari800': {
        'systems': ('atari5200', 'atari800'), 'savestate': 'true', 'libretro_saves': 'false',
    },
    'azahar': {'systems': ('3ds',), 'savestate': 'true', 'libretro_saves': 'true'},
    'b2': {'systems': ('bbcmicro',), 'savestate': 'false', 'libretro_saves': 'false'},
    'bk': {
        'systems': ('bk',), 'savestate': 'true', 'libretro_saves': 'false',
        'core_info_savestate': 'serialized',
        'state_source': 'https://github.com/libretro/bk-emulator/blob/'
                        '92042a753289cedf05e7e6bd8e75849f83e48966/libretro.c#L863-L882',
        'save_refusal': 'BK exports concatenated floppy buffers as SAVE_RAM; '
                        'disk/member ownership requires a format-aware adapter',
    },
    'bluemsx': {
        'systems': ('colecovision', 'msx1', 'msx2', 'msx2+', 'msxturbor', 'spectravideo'),
        'savestate': 'true', 'libretro_saves': 'false',
    },
    'bsnes': {
        'systems': ('gb', 'sgb-msu1', 'snes', 'snes-msu1', 'sufami'),
        'unresolved_members': ('sgb-msu1', 'sufami'),
        'savestate': 'true', 'libretro_saves': 'true',
        'save_formats': {
            'gb': {'battery': 'srm', 'rtc': 'rtc'},
            'snes': {'battery': 'srm', 'rtc': 'rtc'},
            'snes-msu1': {'battery': 'srm', 'rtc': 'rtc'},
        },
    },
    'bsnes-jg': {'systems': ('snes',), 'savestate': 'true', 'libretro_saves': 'true'},
    'bsnes_hd_beta': {
        'systems': ('sgb-msu1', 'snes', 'snes-msu1'),
        'unresolved_members': ('sgb-msu1',),
        'savestate': 'true', 'libretro_saves': 'true',
        'save_formats': {
            'snes': {'battery': 'srm'},
            'snes-msu1': {'battery': 'srm'},
        },
    },
    'cap32': {
        'systems': ('amstradcpc', 'gx4000'), 'savestate': 'true', 'libretro_saves': 'true',
    },
    'crocods': {
        'systems': ('amstradcpc',), 'savestate': 'true', 'libretro_saves': 'false',
    },
    'desmume': {
        'systems': ('nds',), 'savestate': 'true', 'libretro_saves': 'true',
        'save_formats': {'nds': {'battery': 'dsv'}},
    },
    'desmume2015': {'systems': ('nds',), 'savestate': 'true', 'libretro_saves': 'true'},
    'dice': {'systems': ('dice',), 'savestate': 'false', 'libretro_saves': None},
    'dolphin': {
        'systems': ('gamecube', 'triforce', 'wii'), 'unmanifested': ('triforce',),
        'savestate': 'true', 'libretro_saves': 'true',
    },
    'dosbox_pure': {'systems': ('dos',), 'savestate': 'true', 'libretro_saves': 'true'},
    'emuscv': {'systems': ('scv',), 'savestate': 'true', 'libretro_saves': 'false'},
    'ep128emu_core': {
        'systems': ('enterprise',), 'savestate': 'true', 'libretro_saves': 'true',
    },
}


def core_capability(core, system, kind, slot):
    """Report the evidenced naming contract, never native/playable support."""
    row = CORE_EVIDENCE.get(core)
    if row is None or system not in row['systems']:
        return Capability(reason=f'No researched libretro assignment for {core}/{system}')
    if system in row.get('unmanifested', ()):
        return Capability(reason=f'{core}/{system} is absent from the pinned libretro manifest')
    if system in row.get('unresolved_members', ()):
        return Capability(reason=f'{core}/{system}: unresolved linked/subsystem member set '
                          'requires a format-aware adapter')
    if kind == 'state':
        value = row['savestate']
        if value == 'false':
            return Capability('unsupported', 'automated',
                              f'{core} core-info reports savestate=false; '
                              'the installed binary is not validated')
        if value != 'true':
            return Capability(reason=f'{core} savestate metadata is missing or malformed')
        return Capability('available', 'automated',
                          'Source-evidenced RetroArch state naming only; '
                          'native load/compatibility is open')
    if kind == 'save':
        formats = row.get('save_formats', {}).get(system, {})
        if slot in formats:
            return Capability('available', 'automated',
                              'Documented per-content filename only; native loading is open')
        if 'save_refusal' in row:
            return Capability(reason=row['save_refusal'])
        return Capability(reason=f'{core}/{system}: no evidenced exclusive {slot} save format '
                          f"(core-info libretro_saves={row['libretro_saves']!r}); "
                          'shared cards, disks, NAND and containers need a format-aware adapter')
    raise ValueError(f'Invalid artifact kind: {kind}')


def state_filename(base_name, slot, *, strict=False):
    """Preserve legacy slot aliases; installation-bound callers reject unknowns."""
    if strict:
        if slot in ('auto', 'autosave'):
            return f'{base_name}.state.auto'
        if slot == 'quicksave':
            return f'{base_name}.state'
        match = re.fullmatch(r'(?:slot)?([0-9]+)', slot)
        if not match:
            raise ValueError(f'Unknown RetroArch state slot: {slot}')
        number = int(match[1])
        return f'{base_name}.state{number}' if number else f'{base_name}.state'
    if slot in ('auto', 'autosave'):
        return f'{base_name}.state.auto'
    if str(slot).isdigit():
        return f'{base_name}.state{slot}' if int(slot) else f'{base_name}.state'
    match = re.fullmatch(r'slot(\d+)', slot)
    if match:
        return f'{base_name}.state{match[1]}'
    return f'{base_name}.state'
# Source/format evidence is recorded in docs/windows/status/core-b2-evidence.md.
# These are opt-in file contracts, not installed-core or cross-OS support claims.
CORE_FILE_POLICIES = {
    'fbalpha': ('FB Alpha', ('cave', 'cps1', 'cps2', 'cps3', 'fbneo', 'neogeo'), (), True),
    'fbalpha2012': ('FB Alpha 2012', ('cave', 'cps1', 'cps2', 'cps3', 'fbneo'), (), True),
    'fbalpha2012_cps1': ('FB Alpha 2012 CPS-1', ('cps1',), (), True),
    'fbalpha2012_cps2': ('FB Alpha 2012 CPS-2', ('cps2',), (), True),
    'fbalpha2012_cps3': ('FB Alpha 2012 CPS-3', ('cps3',), (), True),
    'fbalpha2012_neogeo': ('FB Alpha 2012 Neo Geo', ('fbneo', 'neogeo'), (), True),
    'fbneo': ('FinalBurn Neo',
              ('cave', 'colecovision', 'cps1', 'cps2', 'cps3', 'fbneo', 'gamegear',
               'mastersystem', 'megadrive', 'msx1', 'msx2', 'msx2+', 'msxturbor',
               'neogeo', 'neogeocd', 'pcengine', 'pcenginecd', 'supergrafx', 'zx81',
               'zxspectrum'), (),
              ('cave', 'cps1', 'cps2', 'cps3', 'fbneo', 'neogeo')),
    'fceumm': ('FCEUmm', ('fds', 'nes'), ('srm',), True),
    'flycast': ('Flycast', ('atomiswave', 'dreamcast', 'naomi', 'naomi2'), (), True),
    'freechaf': ('FreeChaF', ('channelf',), (), True),
    'freeintv': ('FreeIntv', ('intellivision',), (), True),
    'freej2me': ('FreeJ2ME', ('j2me',), (), False),
    'frodo': ('Frodo', ('c64',), (), False),
    'fuse': ('Fuse', ('zx81', 'zxspectrum'), (), ('zxspectrum',)),
    'gambatte': ('Gambatte', ('gb', 'gbc'), ('srm', 'rtc'), True),
    'gearcoleco': ('Gearcoleco', ('adam', 'colecovision'),
                   {'adam': (), 'colecovision': ('srm',)}, True),
    'geargrafx': ('Geargrafx', ('supergrafx',), ('srm',), True),
    'gearsystem': ('Gearsystem', ('gamegear', 'mastersystem', 'multivision', 'sg1000'),
                   ('srm',), True),
    'genesis_plus_gx': ('Genesis Plus GX',
                        ('gamegear', 'mastersystem', 'megacd', 'megadrive',
                         'megadrive-msu', 'sg1000'),
                        {'gamegear': ('srm',), 'mastersystem': ('srm',),
                         'megacd': ('brm',), 'megadrive': ('srm',),
                         'megadrive-msu': ('srm',), 'sg1000': ('srm',)}, True),
    'genesis_plus_gx_wide': ('Genesis Plus GX Wide',
                             ('megacd', 'megadrive', 'megadrive-msu'),
                             {'megacd': ('brm',), 'megadrive': ('srm',),
                              'megadrive-msu': ('srm',)}, True),
    'geolith': ('Geolith', ('neogeo',), ('nv', 'srm'), True),
    'gpsp': ('gpSP', ('gba',), ('srm',), True),
    'gw': ('GW', ('gw', 'lcdgames'), (), False),
    'handy': ('Handy', ('lynx',), (), True),
}

CORE_FILE_OPTION_REQUIREMENTS = {
    ('genesis_plus_gx', 'megacd', 'brm'): ('genesis_plus_gx_system_bram', 'per game'),
    ('genesis_plus_gx_wide', 'megacd', 'brm'): ('genesis_plus_gx_wide_system_bram', 'per game'),
}

_SHARED_BRAM_STEM = re.compile(
    r'(?:scd_[uej]|(?:.*_)?(?:128kbit|256kbit|512kbit|1mbit|2mbit|4mbit)_cart)',
    re.IGNORECASE)

CORE_NATIVE_SAVE_LIMITS = {
    'geolith': (('.neo',), 127, 291),
}

CORE_CUSTOM_SAVE_REASONS = {
    'freej2me': 'Java RMS uses freej2me/rms/<MIDlet-1 name without colons>/<record store>; '
               'suite-name collisions require ownership evidence and a record-store adapter',
    'frodo': 'D64 sectors are written to the mounted image itself; '
             'shared disk media needs a format-aware adapter',
}

CORE_SINGLE_CONTENT_OPTIONS = {
    'gearsystem': ('gearsystem_link_enable', 'Disabled'),
}


def core_file_capability(core, system, kind, format, core_options=None, subsystem=None):
    """Report only the explicitly researched, single-file format contract."""
    if kind not in ('save', 'state'):
        raise ValueError('Invalid RetroArch artifact kind')
    policy = CORE_FILE_POLICIES.get(core)
    if policy is None or system not in policy[1]:
        return Capability(reason='Core/system file layout has not been established')
    single_content = CORE_SINGLE_CONTENT_OPTIONS.get(core)
    if single_content:
        key, value = single_content
        if subsystem is None or key not in (core_options or {}):
            return Capability(reason='Effective single-content launch and core option are unknown')
        if subsystem != '' or core_options[key] != value:
            return Capability('unsupported', 'automated',
                              'Linked/subsystem artifacts require a multi-member identity')
    if kind == 'state':
        if format != 'retroarch-state':
            return Capability('unsupported', 'automated', 'Unknown state format')
        if policy[3] is None or (isinstance(policy[3], tuple) and system not in policy[3]):
            return Capability(reason='Native state or subsystem filename contract has not been established')
        if not policy[3]:
            return Capability('unsupported', 'automated',
                              'Researched core has no frontend savestate support')
    elif kind == 'save':
        formats = policy[2].get(system, ()) if isinstance(policy[2], dict) else policy[2]
        if format not in formats:
            return Capability('unsupported', 'automated',
                              CORE_CUSTOM_SAVE_REASONS.get(
                                  core, 'No exclusive file contract; shared/custom storage needs a format-aware adapter'))
        requirement = CORE_FILE_OPTION_REQUIREMENTS.get((core, system, format))
        if requirement:
            key, value = requirement
            if key not in (core_options or {}):
                return Capability(reason=f'Effective core option {key} is unknown')
            if core_options[key] != value:
                return Capability('unsupported', 'automated',
                                  'Shared BRAM needs a format-aware adapter; only explicit per-game storage is allowed')
    return Capability('available', 'automated',
                      'Synthetic file contract only; installed version and live loading remain unverified')


def core_artifact_name(core, system, content, kind, slot, format, core_options=None,
                       subsystem=None):
    capability = core_file_capability(core, system, kind, format, core_options, subsystem)
    if capability.state != 'available':
        raise NotImplementedError(f'{core}/{system}: {capability.reason}')
    stem = Path(content).stem
    portable_member(stem)
    if kind == 'save':
        if slot != format:
            raise ValueError('Save slot must identify its exact memory component')
        limits = CORE_NATIVE_SAVE_LIMITS.get(core)
        if limits:
            extensions, name_bytes, _ = limits
            if Path(content).suffix.lower() not in extensions:
                raise NotImplementedError('Native save contract requires a resolved supported content extension')
            if len(Path(content).name.encode('utf-8')) > name_bytes:
                raise ValueError('Native save basename would be truncated by the core')
        if ((core, system, format) in CORE_FILE_OPTION_REQUIREMENTS
                and _SHARED_BRAM_STEM.fullmatch(stem)):
            raise ValueError('Per-game filename collides with reserved BRAM storage')
        return f'{stem}.{format}'
    if slot == 'quicksave':
        return f'{stem}.state'
    if slot == 'auto':
        return f'{stem}.state.auto'
    if re.fullmatch(r'slot[1-9][0-9]*', slot):
        return f'{stem}.state{slot[4:]}'
    raise ValueError('Unknown RetroArch state slot')


def core_file_adapter(profile, context, identity, config_file, *,
                      application_dir, session=None, core_options=None,
                      subsystem=None, exclusive=False, writing=lambda: False):
    """Bind an evidenced file to existing installation/launch/save contracts.

    The caller supplies the generated config and resolved launch member, never
    an inferred archive member or a guessed RetroBat runtime configuration.
    """
    profile.require_connected()
    if (profile.frontend != 'retrobat' or profile.runtime != 'retroarch'
            or context.emulator != 'libretro'
            or identity.installation_id != profile.id
            or identity.runtime != profile.runtime or identity.core != context.core):
        raise ValueError('Artifact does not match the selected installation/runtime')
    root = Path(profile.root).resolve()
    if (not Path(config_file).is_file()
            or not Path(config_file).resolve().is_relative_to(root)
            or application_dir is None or not Path(application_dir).is_dir()
            or not Path(application_dir).resolve().is_relative_to(root)):
        raise ValueError('Generated config and application directory must belong to the selected installation')
    content = Path(context.rom)
    if not content.is_file():
        raise ValueError('Resolved launch content must be a file')
    try:
        member = content.resolve().relative_to(Path(profile.roms).resolve()).as_posix()
    except ValueError as error:
        raise ValueError('Launch content is outside the selected installation ROM root') from error
    if identity.member != member:
        raise ValueError('Artifact member does not match resolved launch content')
    filename = core_artifact_name(context.core, context.system, content,
                                  identity.kind, identity.slot, identity.format,
                                  core_options, subsystem)
    library = CORE_FILE_POLICIES[context.core][0]
    directories = effective_directories(
        config_file, content, library,
        {'saves': Path(profile.saves), 'states': Path(profile.states)},
        application_dir=application_dir, session=session)
    root = directories['saves' if identity.kind == 'save' else 'states']
    limits = CORE_NATIVE_SAVE_LIMITS.get(context.core) if identity.kind == 'save' else None
    if limits and len(str(root / filename).encode('utf-8')) > limits[2]:
        raise ValueError('Native save destination would be truncated by the core')
    return FileSaveAdapter(identity, root / filename, writing, exclusive=exclusive)
# Source revisions and limitations: docs/windows/core-b3-evidence.md.
# These are opt-in filename contracts, not installation/runtime capabilities.
CORE_FILE_LAYOUTS = {
    'hatari': (('atarist',), (), True),
    'hatarib': (('atarist',), (), True),
    'holani': (('lynx',), (), True),
    'jollycv': (('colecovision', 'crvision'), ('srm',), True),
    'kronos': (('saturn', 'segastv'), (), True),
    'm2000': (('p2000t',), (), True),
    'mame': (tuple("""
        adam advision apfm1000 apple2 apple2gs aquarius arcadia archimedes
        astrocade atom bbcmicro camplynx casloopy cave cdi coco crvision
        electron fm7 fmtowns gaelco gamate gamecom gamepock gmaster gp32 gw
        hbmame lcdgames mame megaduck model2 neogeo64 odyssey2 oricatmos
        pegasus pv1000 scv segastv supracan ti99 tutor tvgames vc4000 vg5k
        vsmile xegs zinc
        """.split()), (), True),
    'mame2000': (('mame',), (), False),
    'mame2003_midway': (('mame',), (), True),
    'mame2010': (('mame', 'segastv'), (), False),
    'mame2014': (('gaelco', 'mame', 'segastv'), (), None),
    'mednafen_gba': (('gba',), ('sav-md5', 'eep-md5', 'srm'), True),
    'mednafen_lynx': (('lynx',), (), True),
    'mednafen_ngp': (('ngp', 'ngpc'), ('flash',), True),
    'mednafen_pce': (('pcengine', 'pcenginecd'), ('srm',), True),
    'mednafen_pce_fast': (('pcengine', 'pcenginecd'), ('srm',), True),
    'mednafen_pcfx': (('pcfx',), ('srm',), True),
    'mednafen_psx_hw': (('psx',), (), True),
    'mednafen_saturn': (('saturn',), (), True),
    'mednafen_snes': (('snes',), ('srm', 'rtc'), True),
    'mednafen_supergrafx': (('supergrafx',), ('srm',), True),
    'mednafen_vb': (('virtualboy',), ('srm',), True),
    'mednafen_wswan': (('wswan', 'wswanc'), ('srm',), True),
    'melonds': (('nds',), ('sav',), True),
    'melondsds': (('nds',), ('srm',), True),
}

_SAVE_FILENAMES = {
    'srm': '{stem}.srm', 'rtc': '{stem}.rtc', 'flash': '{stem}.flash',
    'sav': '{stem}.sav', 'sav-md5': '{stem}.{md5}.sav',
    'eep-md5': '{stem}.{md5}.eep',
}

_SAVE_MODE_OPTIONS = {
    'mednafen_gba': ('gba_use_mednafen_save_method', {
        'mednafen': ('sav-md5', 'eep-md5'), 'libretro': ('srm',),
    }),
}

_NO_FRONTEND_SAVE_RAM = {'holani', 'mednafen_lynx', 'mame2000'}


def core_artifact_paths(core, system, content_path, config_file, library_name,
                        kind, defaults, *, save_format=None, slot=None,
                        rom_md5=None, application_dir=None, session=None,
                        core_options=None):
    """Resolve only documented per-content files using the existing RA layers.

    Callers supply the actual loaded member, runtime library name, generated
    config and session settings. No RetroBat template/installation root is
    silently substituted. Paths are not proof of native format compatibility;
    restore still needs SaveIdentity, exclusive ownership and a version policy.
    """
    if core not in CORE_FILE_LAYOUTS:
        raise NotImplementedError(f'Unresearched core file layout: {core}')
    systems, formats, states = CORE_FILE_LAYOUTS[core]
    if system not in systems:
        raise ValueError(f'{core} is not a pinned manifest variant for {system}')
    if (not isinstance(library_name, str) or not library_name
            or portable_member(library_name).name != library_name):
        raise ValueError('Actual runtime library name must be one portable component')
    content = Path(content_path)
    if not content.is_absolute():
        raise ValueError('Exact loaded content path must be absolute')
    if '#' in str(content):
        raise ValueError('Archive-qualified content requires an explicitly resolved member path')
    portable_member(content.name)
    if kind == 'save':
        if save_format not in formats:
            reason = ('source exports no frontend save RAM; native storage unsupported'
                      if core in _NO_FRONTEND_SAVE_RAM
                      else 'save layout unknown or shared/container storage')
            raise NotImplementedError(
                f'{core}/{system}: {reason}; '
                'requires a format-aware adapter, never a whole-file fallback')
        if core in _SAVE_MODE_OPTIONS:
            option, modes = _SAVE_MODE_OPTIONS[core]
            mode = (core_options or {}).get(option)
            if mode not in modes:
                raise NotImplementedError(f'{core}: effective {option} is unknown')
            if save_format not in modes[mode]:
                raise ValueError(f'{core}: save format does not match effective {option}')
        if save_format.endswith('-md5') and (
                not isinstance(rom_md5, str)
                or not re.fullmatch(r'[0-9a-f]{32}', rom_md5)):
            raise ValueError('Core-computed ROM MD5 is required; archive hashes are not substitutes')
        filename = _SAVE_FILENAMES[save_format].format(stem=content.stem, md5=rom_md5)
        root_key = 'saves'
    elif kind == 'state':
        if states is not True:
            reason = ('source declares no serialization' if states is False
                      else 'driver/version-specific serialization remains unknown')
            raise NotImplementedError(f'{core}/{system}: {reason}')
        suffix = state_suffix(slot)
        if suffix is None:
            raise ValueError('State slot must be a numbered bank slot or auto')
        filename = content.stem + suffix
        root_key = 'states'
    else:
        raise ValueError('Artifact kind must be save or state')
    portable_member(filename)
    directories = effective_directories(
        config_file, content, library_name, defaults, application_dir, session)
    if root_key not in directories:
        raise NotImplementedError(f'{core}/{system}: effective {root_key} directory is unknown')
    if not directories[root_key].is_absolute():
        raise ValueError(f'{core}/{system}: effective {root_key} directory must be absolute')
    path = directories[root_key] / filename
    return ({'payload': path, 'thumbnail': path.with_name(path.name + '.png')}
            if kind == 'state' else {'payload': path})
# Library names select RetroArch's override/sorting folders, not manifest IDs.
# None is deliberately not an empty list: the save layout is not established.
CORE_LAYOUTS = {
    'mesen': ('Mesen', ('fds', 'nes'), ('.srm',), True),
    'mesen-s': ('Mesen-S', ('gb', 'satellaview', 'sgb', 'snes', 'snes-msu1'), ('.srm',), True),
    'mgba': ('mGBA', ('gba', 'sgb'), ('.srm',), True),
    'mupen64plus_next': ('Mupen64Plus-Next', ('n64', 'n64dd'), ('.srm',), True),
    'nekop2': ('Neko Project II', ('pc98',), None, True),
    'neocd': ('NeoCD', ('neogeocd',), None, True),
    'nestopia': ('Nestopia', ('fds', 'nes'), ('.srm',), True),
    'noods': ('NooDS', ('nds',), ('.sav',), True),
    'np2kai': ('Neko Project II kai', ('pc98',), None, True),
    'o2em': ('O2EM', ('odyssey2',), (), True),
    'opera': ('Opera', ('3do',), ('.srm',), True),
    'parallel_n64': ('ParaLLEl N64', ('n64', 'n64dd'), ('.srm',), True),
    'pcsx2': ('pcsx2', ('ps2',), None, True),
    'pcsx_rearmed': ('PCSX-ReARMed', ('psx',), None, True),
    'pd777': ('PD777', ('cassettevision',), (), False),
    'picodrive': ('PicoDrive', ('gamegear', 'mastersystem', 'megacd', 'megadrive', 'sega32x'), ('.srm',), True),
    'pokemini': ('PokeMini', ('pokemini',), ('.eep',), True),
    'potator': ('Potator', ('supervision',), (), True),
    'ppsspp': ('PPSSPP', ('psp',), None, True),
    'prosystem': ('ProSystem', ('atari7800',), (), True),
    'puae': ('PUAE', ('amiga1200', 'amiga4000', 'amiga500', 'amigacd32', 'amigacdtv'), None, True),
    'px68k': ('PX68K', ('x68000',), None, True),
    'quasi88': ('QUASI88', ('pc88',), None, True),
    'race': ('RACE', ('ngp', 'ngpc'), ('.ngf',), True),
    'same_cdi': ('SAME_CDI', ('cdi',), None, True),
}

# Per-system exceptions and option-dependent ownership stay in one shared table.
CORE_SAVE_RULES = {
    ('mesen', 'fds'): (None, ('.ips',)),
    ('mgba', 'sgb'): (None, ('.srm', '.rtc')),
    ('mupen64plus_next', 'n64dd'): None,
    ('parallel_n64', 'n64dd'): None,
    ('picodrive', 'megacd'): None,
    ('nestopia', 'fds'): ('nestopia_fds_savefile_format', {
        'sav_ups': ('.sav',), 'ups': ('.ups',), 'ips': ('.ips',)}),
    ('opera', '3do'): ('opera_nvram_storage', {'per game': ('.srm',)}),
    ('neocd', 'neogeocd'): ('neocd_per_content_saves', {'On': ('.srm',)}),
    ('puae', 'amigacd32'): ('puae_shared_nvram', {'disabled': ('.nvr',)}),
    ('puae', 'amigacdtv'): ('puae_shared_nvram', {'disabled': ('.nvr',)}),
    ('quasi88', 'pc88'): ('q88_save_to_disk_image', {'disabled': ('.srm',)}),
}


def core_artifact_names(core, system, member, kind, slot='quicksave', options=None):
    """Exact per-content candidates; never infer ownership from a shared root.

    Documentation evidence and unresolved layouts are recorded in the CORE
    status files. A candidate is not proof that a title has a native save.
    """
    if core not in CORE_LAYOUTS:
        raise NotImplementedError(f'Unresearched core: {core}')
    _, systems, suffixes, states = CORE_LAYOUTS[core]
    if system not in systems:
        raise ValueError(f'{core} is not listed for manifest system {system}')
    member = portable_member(member)
    if member.suffix.lower() in ('.zip', '.7z'):
        raise NotImplementedError('Archive launch member identity is unresolved')
    stem = member.stem
    options = options or {}
    if kind == 'state':
        if not states:
            raise NotImplementedError(f'{core}: savestate support is not established for the installed version')
        if slot == 'quicksave':
            suffix = '.state'
        elif slot == 'auto':
            suffix = '.state.auto'
        elif isinstance(slot, str) and re.fullmatch(r'slot[1-9][0-9]*', slot):
            suffix = '.state' + slot[4:]
        else:
            raise ValueError(f'Invalid RetroArch state slot: {slot}')
        return (stem + suffix, stem + suffix + '.png')
    if kind != 'save':
        raise ValueError(f'Invalid artifact kind: {kind}')
    if core == 'quasi88' and member.suffix.lower() not in ('.d88', '.u88'):
        raise NotImplementedError(
            'QUASI88 saves are per disk, not per playlist/subsystem; exact disk identity is required')
    if (core, system) in CORE_SAVE_RULES:
        rule = CORE_SAVE_RULES[core, system]
        if rule is None:
            suffixes = None
        else:
            option, modes = rule
            if option is None:
                suffixes = modes
            else:
                mode = options.get(option)
                if mode not in modes:
                    raise NotImplementedError(
                        f'{core}/{system}: effective {option} is shared or unresolved; no whole-file fallback')
                suffixes = modes[mode]
    if suffixes is None:
        raise NotImplementedError(f'{core}/{system}: shared storage or unverified save layout; no whole-file fallback')
    if not suffixes:
        raise NotImplementedError(f'{core}: no frontend battery save documented; disk/container writes remain unverified')
    return tuple(stem + suffix for suffix in suffixes)


def core_installation_artifact_paths(profile, identity, system, content_path, config_file,
                        *, working_dir, application_dir=None, session=None, options=None):
    """Resolve selected-installation artifacts using actual generated config.

    Candidates are read-only, not an assertion of exclusive file ownership.
    Before writing, F3's adapter must establish ownership (including collisions
    between equal content stems) and exclude the running emulator.
    The caller supplies F2/F3's exact member/version identity and launch config.
    No RetroBat defaults are synthesized from the shipped template: its empty
    state directory and generated launcher settings are not effective roots.
    """
    profile.require_connected()
    if profile.frontend != 'retrobat' or identity.installation_id != profile.id:
        raise ValueError('Artifact does not belong to the selected RetroBat installation')
    if identity.runtime != 'retroarch':
        raise ValueError('Core artifacts require a RetroArch runtime identity')
    content = Path(content_path)
    if not all(Path(path).is_absolute() for path in (content, config_file, working_dir)):
        raise ValueError('Core artifacts require absolute content, config and launch working directory')
    expected = Path(profile.roms).joinpath(*portable_member(identity.member).parts)
    if (content != expected or content.resolve() != expected.resolve()
            or not expected.resolve().is_relative_to(Path(profile.roms).resolve())):
        raise ValueError('Resolved launch content does not match the exact RomM member')
    names = core_artifact_names(identity.core, system, identity.member,
                                identity.kind, identity.slot, options)
    library = CORE_LAYOUTS[identity.core][0]
    roots = effective_directories(config_file, content, library, {},
                                  application_dir, session, working_dir=working_dir)
    key = 'saves' if identity.kind == 'save' else 'states'
    if key not in roots:
        raise NotImplementedError(f'Effective RetroArch {key} directory is unknown')
    return tuple(roots[key] / name for name in names)


def read_config(path, seen=()):
    path = Path(path)
    identity = path.resolve()
    if identity in seen:
        raise ValueError(f"Recursive RetroArch config include: {path}")
    values, includes = {}, []
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        include = re.fullmatch(r'\s*#include\s+"([^"]+)"\s*', line)
        if include:
            includes.append(path.parent / include[1])
            continue
        match = re.fullmatch(r'\s*(\w+)\s*=\s*(?:"([^"]*)"|([^#\s]+))\s*(?:#.*)?', line)
        if match:
            values.setdefault(match[1], match[2] if match[2] is not None else match[3])
    # Includes are read-only fallback entries in libretro-common/config_file.c.
    for include in includes:
        for key, value in read_config(include, (*seen, identity)).items():
            values.setdefault(key, value)
    return values


def expand_path(value, application_dir, home, working_dir):
    """Expand RetroArch's :/ (application) and ~/ tokens, not shell variables.

    The path flavor is supplied by the caller, permitting Windows drive/UNC
    fixture checks on a non-Windows host without touching those paths.
    """
    if value.startswith((':/', ':\\')):
        if application_dir is None:
            raise ValueError('RetroArch application directory is unknown for :/ path')
        return application_dir / value[2:]
    if value.startswith(('~/', '~\\')):
        return home / value[2:]
    path = type(working_dir)(value)
    if path.drive and not path.is_absolute():
        raise ValueError(f"Ambiguous drive-relative RetroArch path: {value}")
    return path if path.is_absolute() else working_dir / path


def effective_directories(config_file, content_path, core_name, defaults,
                          application_dir=None, session=None, *, append_configs=(),
                          home=None, working_dir=None):
    """Resolve base -> core -> content-directory -> game -> session settings.

    Non-directory roots are refused rather than redirected to an unrelated
    installation. Directory creation belongs to the restore caller.
    """
    config_file, content = Path(config_file), Path(content_path)
    values = read_config(config_file)
    for append in append_configs:
        values.update(read_config(append))
    home = Path.home() if home is None else Path(home)
    cwd = Path.cwd() if working_dir is None else Path(working_dir)
    if core_name and values.get('auto_overrides_enable', 'true').lower() not in ('false', '0'):
        root = values.get('rgui_config_directory', '')
        override_dir = (expand_path(root, application_dir, home, cwd)
                        if root and root != 'default' else config_file.parent / 'config')
        folder = override_dir / core_name
        for name in (core_name, content.parent.name, content.stem):
            override = folder / f'{name}.cfg'
            if override.is_file():
                values.update(read_config(override))
    values.update(session or {})
    result = {}
    for kind, key, token in (('saves', 'savefile_directory', 'savefiles'),
                             ('states', 'savestate_directory', 'savestates')):
        raw = values.get(key, '')
        base = (expand_path(raw, application_dir, home, cwd)
                if raw and raw != 'default' else defaults.get(kind))
        if values.get(f'{token}_in_content_dir', 'false').lower() in ('true', '1'):
            base = content.parent
        if base is None:
            continue
        base = Path(base)
        if base.exists() and not base.is_dir():
            raise ValueError(f"RetroArch {key} is not a directory: {base}")
        if core_name:
            if values.get(f'sort_{token}_by_content_enable', 'false').lower() in ('true', '1'):
                base /= content.parent.name
            if values.get(f'sort_{token}_enable', 'false').lower() in ('true', '1'):
                base /= core_name
        result[kind] = base
    return result


def _raise_scan_error(error):
    raise error


def resolve_core_artifacts(profile, context, identity, *, config_file,
                           core_name, exclusive=False, subsystem=False,
                           append_configs=(), session=None, home=None,
                           working_dir=None):
    """Resolve an opt-in F3 artifact from explicit F2/F3 launch identity.

    The launcher must supply its generated config, appendconfigs, working
    directory and actual library name. No RetroBat template or profile root
    substitutes for a missing effective runtime directory.
    """
    profile.require_connected()
    if (profile.frontend != 'retrobat' or context.emulator != 'libretro'
            or identity.installation_id != profile.id
            or identity.runtime != 'retroarch' or identity.core != context.core):
        raise ValueError('Artifact does not match the selected RetroBat libretro installation')
    content = Path(context.rom)
    roms = Path(profile.roms)
    if not content.is_absolute() or not roms.is_absolute():
        raise ValueError('Core artifacts require native absolute content paths')
    member = portable_member(identity.member)
    if content.resolve(strict=True) != roms.joinpath(*member.parts).resolve():
        raise ValueError('Artifact member differs from the exact launched content')
    if (not content.resolve().is_relative_to(roms.resolve())
            or any(_is_link(path) for path in (content, *content.parents)
                   if path == roms or roms in path.parents)):
        raise ValueError('Artifact content must not escape or alias the selected ROM root')
    if not exclusive or subsystem:
        raise NotImplementedError('Shared storage and subsystem/member sets require '
                                  'a format-aware adapter; whole-file fallback is refused')
    portable_member(core_name)
    if '/' in core_name:
        raise ValueError('The actual core library name must be one path component')
    config_file = Path(config_file)
    application_dir = Path(profile.root) / 'emulators' / 'retroarch'
    if (not config_file.is_absolute()
            or not config_file.resolve(strict=True).is_relative_to(
                application_dir.resolve(strict=True))):
        raise ValueError('Generated RetroArch config must belong to the selected installation')
    capability = core_capability(context.core, context.system, identity.kind, identity.slot)
    if capability.state != 'available':
        raise NotImplementedError(capability.reason)
    if identity.kind == 'state':
        if identity.format != 'retroarch-state':
            raise ValueError('Unknown RetroArch state format')
        name = state_filename(content.stem, identity.slot, strict=True)
        kind = 'states'
    else:
        extension = CORE_EVIDENCE[context.core]['save_formats'][context.system][identity.slot]
        if identity.format != extension:
            raise ValueError('Artifact format does not match the documented save extension')
        name, kind = f'{content.stem}.{extension}', 'saves'
    portable_member(name)
    if working_dir is None or home is None:
        raise ValueError('The launch working directory and home must be explicit')
    if not Path(working_dir).is_absolute() or not Path(home).is_absolute():
        raise ValueError('The launch working directory and home must be absolute')
    if any(not Path(path).is_absolute() for path in append_configs):
        raise ValueError('Append configs must be explicit absolute launch paths')
    directories = effective_directories(
        config_file, content, core_name, {}, application_dir, session,
        append_configs=append_configs, home=home, working_dir=working_dir)
    if kind not in directories:
        raise NotImplementedError(f'Effective RetroArch {kind} directory is unknown; '
                                  'provide the generated launch configuration')
    destination = directories[kind] / name
    if any(_is_link(path) for path in (destination, *destination.parents)):
        raise ValueError('Artifact destination must not alias shared storage through symlinks')
    for folder, subfolders, files in os.walk(roms, onerror=_raise_scan_error):
        if any(_is_link(Path(folder) / child) for child in subfolders):
            raise NotImplementedError('Linked ROM directories prevent exclusive '
                                      'artifact ownership verification')
        for filename in files:
            other = Path(folder) / filename
            if other == content or other.stem.casefold() != content.stem.casefold():
                continue
            other_directories = effective_directories(
                config_file, other, core_name, {}, application_dir, session,
                append_configs=append_configs, home=home, working_dir=working_dir)
            other_directory = other_directories.get(kind)
            if (other_directory is not None
                    and str(other_directory.resolve()).casefold()
                    == str(directories[kind].resolve()).casefold()):
                raise NotImplementedError('Same-stem content shares the effective artifact '
                                          'directory; exclusive ownership is unproven')
    result = {'payload': destination}
    if identity.kind == 'state':
        result['thumbnail'] = destination.with_name(destination.name + '.png')
    return result
