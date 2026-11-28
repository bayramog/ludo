"""Synthetic installation builder used by engine and transport tests."""

import json
import os
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

FIXTURE = json.loads((Path(__file__).parent / 'fixtures' / 'emudeck' / 'windows.json')
                     .read_text(encoding='utf-8'))


def esde(root, roms, legacy=False, portable_home=''):
    root.mkdir(parents=True, exist_ok=True)
    (root / 'ES-DE.exe').write_bytes(b'synthetic executable, never run')
    (root / 'portable.txt').write_text(portable_home, encoding='utf-8')
    home = (root / portable_home).resolve()
    config = home / ('.emulationstation' if legacy else 'ES-DE')
    settings = config / ('es_settings.xml' if legacy else 'settings/es_settings.xml')
    settings.parent.mkdir(parents=True, exist_ok=True)
    xml = ET.Element('settings')
    ET.SubElement(xml, 'string', name='ROMDirectory', value=str(roms))
    ET.SubElement(xml, 'string', name='MediaDirectory', value=str(roms.parent / 'media'))
    settings.write_bytes(b'<?xml version="1.0"?>\r\n' + b'\r\n'.join(
        ET.tostring(node, encoding='utf-8') for node in xml))
    systems = root / 'resources' / 'systems' / 'windows' / 'es_systems.xml'
    systems.parent.mkdir(parents=True, exist_ok=True)
    systems.write_text(FIXTURE['systems'], encoding='utf-8')
    return config


def managed(root, library=None):
    library = library or root / 'Custom storage'
    frontend, emulators = root / 'Frontend', root / 'Custom runtimes'
    state = root / 'EmuDeck' / 'settings.ps1'
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text('\n'.join(FIXTURE['settings']).format(
        library=library, frontend=frontend, emulators=emulators), encoding='utf-8')
    esde(frontend, library / 'roms')
    cfg = emulators / 'RetroArch' / 'retroarch.cfg'
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text('savefile_directory = "../../runtime-saves"\n'
                   'savestate_directory = "../../runtime-states"\n'
                   'system_directory = "../../runtime-bios"\n'
                   'libretro_directory = "cores"\n', encoding='utf-8')
    return state, frontend, emulators, library


def directory_link(link, target):
    if os.name == 'nt':
        subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(link), str(target)],
                       check=True, capture_output=True)
    else:
        link.symlink_to(target, target_is_directory=True)


def remove_directory_link(link):
    if os.name == 'nt':
        link.rmdir()
    else:
        link.unlink()
