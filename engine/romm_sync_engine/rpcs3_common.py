"""What every RPCS3 on this machine shares: standalone, RetroDECK's, the core.

Where it keeps its drives (vfs.yml) and how its firmware goes in.
"""
import json
import logging
import os
import re
import subprocess
from pathlib import Path

IS_WINDOWS = os.name == 'nt'
FIRMWARE = 'PS3UPDAT.PUP'
_EMULATOR_DIR = '$(EmulatorDir)'


def _vfs_value(text, key):
    """One path of a vfs.yml as written there, or ''."""
    m = re.search(rf'''^["']?{re.escape(key)}["']?:[ \t]*(.*?)[ \t\r]*$''', text, re.M)
    value = m.group(1) if m else ''
    if len(value) > 1 and value[0] == value[-1] == "'":
        return value[1:-1].replace("''", "'")
    if len(value) > 1 and value[0] == value[-1] == '"':
        try:
            return json.loads(value)    # the same escapes, for a path
        except ValueError:
            return value[1:-1]
    return value


def drive(config, name):
    """Where an RPCS3 with its settings in ``config`` keeps ``name``
    ('dev_hdd0', 'dev_flash'), existing or not.

    As RPCS3 reads vfs.yml (vfs_config.cpp): an empty or missing entry is the
    default, $(EmulatorDir)<name>/, and an empty $(EmulatorDir) is the settings
    folder.
    """
    config = Path(config)
    try:
        text = (config / 'vfs.yml').read_text(encoding='utf-8', errors='replace')
    except OSError:
        text = ''
    root = _vfs_value(text, _EMULATOR_DIR) or str(config)
    value = _vfs_value(text, f'/{name}/') or f'{_EMULATOR_DIR}{name}/'
    return Path(value.replace(_EMULATOR_DIR, root.rstrip('/') + '/'))


def firmware_installed(dev_flash):
    return (Path(dev_flash) / 'vsh/etc/version.txt').is_file()


def run_headless(cmd, run, timeout, env=None):
    """Run RPCS3's headless ``cmd`` to its end. Its exit code says nothing: it
    aborts while closing, even after a good run.

    Without a core dump: the system would save its memory to disk, gigabytes of
    it, and RPCS3 would not end for minutes.
    """
    if not IS_WINDOWS:
        cmd = ['sh', '-c', 'ulimit -c 0; exec "$@"', 'sh', *cmd]
    run(cmd,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, timeout=timeout, env=env)


def install_firmware(dev_flash, bios_dir, argv, run=subprocess.run, env=None):
    """Install the PS3 firmware if it isn't yet. An error message, or None.

    ``argv(folder, args)`` is the command that runs this RPCS3 with ``args``,
    reading ``folder``.
    """
    if firmware_installed(dev_flash):
        return None
    pup = _find_firmware(bios_dir)
    if pup is None:
        return f"PS3 games need a firmware file that isn't here: {FIRMWARE}"
    try:
        # Headless is the one mode that asks nothing.
        run_headless(argv(pup.parent, ['--headless', '--installfw', str(pup)]), run, 300, env)
    except subprocess.TimeoutExpired:
        # Half an install must not pass for a whole one next time.
        (Path(dev_flash) / 'vsh/etc/version.txt').unlink(missing_ok=True)
    except OSError:
        pass
    if not firmware_installed(dev_flash):
        return f'The PS3 firmware could not be installed. Check {FIRMWARE} and try again.'
    return None


def hide_welcome(config):
    """Turn off RPCS3's "Welcome" window, which opens over the game and can't be
    closed with a controller. Its other settings stay as they are. Never fatal.
    """
    path = Path(os.path.realpath(Path(config) / 'GuiConfigs/CurrentSettings.ini'))
    key, off = b'infoBoxEnabledWelcome', b'infoBoxEnabledWelcome=false'
    try:
        try:
            lines = path.read_bytes().splitlines()
        except FileNotFoundError:
            lines = []
        section, header, found = b'', None, None
        for i, line in enumerate(lines):
            text = line.strip()
            if text.startswith(b'[') and text.endswith(b']'):
                section = text
                if text == b'[main_window]' and header is None:
                    header = i
            elif section == b'[main_window]' and text.split(b'=')[0].strip() == key:
                found = i
        if found is not None:
            if lines[found].strip() == off:
                return
            lines[found] = off
        elif header is not None:
            lines.insert(header + 1, off)
        else:
            lines += [b'[main_window]', off]
        path.parent.mkdir(parents=True, exist_ok=True)
        new = path.with_name(path.name + '.ludo')
        new.write_bytes(b'\n'.join(lines) + b'\n')
        os.replace(new, path)
    except OSError as e:
        logging.warning(f"RPCS3's welcome window could not be turned off: {e}")


def _find_firmware(bios_dir):
    if not bios_dir:
        return None
    for folder in (Path(bios_dir), Path(bios_dir) / 'rpcs3'):
        try:
            for f in sorted(folder.iterdir()):
                if f.name.upper() == FIRMWARE and f.is_file():
                    return f
        except OSError:
            continue
    return None
