"""Read-only RetroArch directory resolution and recoverable artifact writes."""

import re
from pathlib import Path
from .installations import Capability
from .save_adapters import FileSaveAdapter, portable_member, replace_artifacts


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
                          application_dir=None, session=None):
    """Resolve base -> core -> content-directory -> game -> session settings.

    Non-directory roots are refused rather than redirected to an unrelated
    installation. Directory creation belongs to the restore caller.
    """
    config_file, content = Path(config_file), Path(content_path)
    values = read_config(config_file)
    home, cwd = Path.home(), Path.cwd()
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
