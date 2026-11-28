"""Read-only discovery against versioned source fixtures and synthetic overrides."""
import ctypes
from dataclasses import asdict
import os
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import pytest

from romm_sync_engine import retrobat


FIXTURES = Path(__file__).parent / "fixtures" / "retrobat" / "8.3.1"


def installation(root):
    local = root / "emulationstation"
    home = local / ".emulationstation"
    home.mkdir(parents=True)
    shutil.copyfile(FIXTURES / "emulatorLauncher.cfg", local / "emulatorLauncher.cfg")
    for name in ("es_systems.cfg", "es_settings.cfg"):
        shutil.copyfile(FIXTURES / name, home / name)
    overrides(SimpleNamespace(home=home), [])
    (local / "emulatorLauncher.exe").write_bytes(b"fixture, not executable")
    for name in ("bios", "saves", "screenshots", "roms/snes", "emulators/retroarch",
                 "emulators/snes9x", "system"):
        (root / name).mkdir(parents=True, exist_ok=True)
    (root / "system/version.info").write_text("8.3.1", encoding="utf-8")
    (root / "roms/snes/冒険 #= game.sfc").write_bytes(b"fixture")
    return retrobat.inspect_installation(root)


@pytest.fixture
def installed(tmp_path):
    return installation(tmp_path / "Portable 遊戲" / "RetroBat")


def resolve(installed, **kwargs):
    return retrobat.resolve_game(installed.root, installed.id, "snes", "冒険 #= game.sfc", **kwargs)


def overrides(installed, entries):
    config = ET.Element("config")
    # Synthetic, evidenced choices: the launcher otherwise needs embedded YAML defaults.
    for name, value in [("emulator", "libretro"), ("core", "snes9x"), *entries]:
        ET.SubElement(config, "string", name=name, value=value)
    ET.ElementTree(config).write(Path(installed.home) / "es_settings.cfg", encoding="utf-8")


def snapshot(root):
    return {str(p.relative_to(root)): (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
            for p in root.rglob("*")}


def directory_link(link, target):
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                       check=True, capture_output=True)
    else:
        link.symlink_to(target, target_is_directory=True)


def test_clean_machine_multiple_portable_roots_are_read_only(tmp_path, installed):
    other = installation(tmp_path / "Other RetroBat")
    before = snapshot(tmp_path)
    result = retrobat.discover_installations([installed.root, other.root, installed.root], drives=[])
    assert result["installations"] == [asdict(installed), asdict(other)]
    assert result["selection_required"] and result["errors"] == []
    assert snapshot(tmp_path) == before
    assert installed.id != other.id
    assert resolve(installed)["effective"]["core"] == "snes9x"
    assert snapshot(tmp_path) == before


def test_no_installation_does_not_create_anything(tmp_path):
    assert retrobat.discover_installations([], drives=[tmp_path]) == {
        "installations": [], "errors": [], "selection_required": True}
    assert list(tmp_path.iterdir()) == []


def test_drive_candidates_and_explicit_nonstandard_folders(tmp_path):
    standard = installation(tmp_path / "RetroBat")
    result = retrobat.discover_installations([], drives=[tmp_path])
    assert result["installations"][0]["id"] == standard.id


def test_long_unicode_root(tmp_path):
    root = tmp_path
    for i in range(8):
        root = root / (f"Portable {i} " + "遊戲" * 12)
    installed = installation(root / "RetroBat")
    assert len(installed.root) > 260
    result = retrobat.discover_installations([installed.root], drives=[])
    assert [item["id"] for item in result["installations"]] == [installed.id]
    assert not result["errors"]
    assert resolve(installed)["effective"]["core"] == "snes9x"


def test_alias_deduplication(tmp_path, installed):
    alias = tmp_path / "Alias"
    directory_link(alias, Path(installed.root))
    result = retrobat.discover_installations([str(alias), installed.root], drives=[])
    assert [item["id"] for item in result["installations"]] == [installed.id]
    assert not result["errors"]


def test_changed_volume_identity_requires_new_selection(monkeypatch, installed):
    monkeypatch.setattr(retrobat, "_volume_identity", lambda path: "replacement-volume")
    with pytest.raises(retrobat.RetroBatError, match="replaced"):
        resolve(installed)


def test_disconnected_selected_root_never_falls_back(tmp_path, installed):
    other = installation(tmp_path / "Other")
    moved = Path(installed.root).with_name("Moved")
    Path(installed.root).rename(moved)
    with pytest.raises(retrobat.RetroBatError, match="unavailable"):
        resolve(installed)
    with pytest.raises(retrobat.RetroBatError, match="moved"):
        retrobat.inspect_installation(moved, installed.id)
    assert retrobat.discover_installations([installed.root, other.root], drives=[])["errors"]


def test_replacement_at_same_path_requires_new_selection(installed):
    root = Path(installed.root)
    root.rename(root.with_name("Original"))
    replacement = installation(root)
    assert installed.id != replacement.id
    with pytest.raises(retrobat.RetroBatError, match="replaced"):
        resolve(installed)


def test_same_rom_name_never_leaks_overrides_or_save_paths(tmp_path, installed):
    other = installation(tmp_path / "Other")
    overrides(installed, [("snes.core", "bsnes")])
    assert resolve(installed)["effective"]["core"] == "bsnes"
    assert resolve(other)["effective"]["core"] == "snes9x"
    assert resolve(installed)["installation"]["paths"]["saves"] != resolve(other)["installation"]["paths"]["saves"]


def test_global_system_game_core_and_explicit_arguments(installed):
    overrides(installed, [("global.core", "bsnes"), ("SNES.core", "mesen-s"),
                         ('SNES["冒険  game.sfc"].core', "snes9x2005"),
                         ("unrelated.preference", "not part of discovery")])
    effective = resolve(installed)["effective"]
    assert effective == {"emulator": "libretro", "core": "snes9x2005"}
    assert resolve(installed, core="bsnes")["effective"]["core"] == "bsnes"


def test_emulator_choice_does_not_fabricate_its_own_default_core(installed):
    Path(installed.root, "emulators/mednafen").mkdir()
    overrides(installed, [("snes.emulator", "mednafen")])
    with pytest.raises(retrobat.RetroBatError, match="Core choice"):
        resolve(installed)
    effective = resolve(installed, core="snes")["effective"]
    assert effective["emulator"] == "mednafen" and effective["core"] == "snes"
    overrides(installed, [("snes.core", "uninstalled")])
    with pytest.raises(retrobat.RetroBatError, match="Core choice"):
        resolve(installed)


def test_external_save_drive_disconnect_is_explicit(tmp_path, installed):
    saves = tmp_path / "External saves"
    saves.mkdir()
    config = Path(installed.root, "emulationstation/emulatorLauncher.cfg")
    with config.open("a", encoding="utf-8") as file:
        file.write(f"\nsaves={saves}\n")
    assert resolve(installed)["installation"]["paths"]["saves"] == str(saves)
    saves.rmdir()
    with pytest.raises(retrobat.RetroBatError, match="unavailable"):
        resolve(installed)


def test_user_system_inventory_default_and_ambiguous_overrides(installed):
    overrides(installed, [("snes.emulator", "snes9x"), ("snes.core", "standalone")])
    path = Path(installed.home) / "es_systems_user.cfg"
    path.write_text('<systemList><system><name>snes</name><emulators>'
                    '<emulator name="snes9x"><cores><core default="true">standalone</core>'
                    '</cores></emulator></emulators></system></systemList>', encoding="utf-8")
    assert resolve(installed)["effective"]["emulator"] == "snes9x"
    assert resolve(installed)["emulator_folder"].endswith("snes9x")
    shutil.copyfile(path, path.with_name("es_systems_second.cfg"))
    with pytest.raises(retrobat.RetroBatError, match="ambiguous"):
        resolve(installed)


def test_launcher_relative_overrides_and_gamelist_media(installed):
    root = Path(installed.root)
    (root / "custom saves").mkdir()
    with (root / "emulationstation/emulatorLauncher.cfg").open("a", encoding="utf-8") as file:
        file.write("\nsaves=.\\..\\custom saves\n")
    (root / "roms/snes/gamelist.xml").write_text(
        '<gameList><game><path>./冒険 #= game.sfc</path><image>./images/封面.png</image>'
        '</game></gameList>', encoding="utf-8")
    result = resolve(installed)
    assert result["installation"]["paths"]["saves"] == str(root / "custom saves")
    assert result["media"]["image"] == str(root / "roms/snes/images/封面.png")


@pytest.mark.parametrize("relative", ["saves", "roms/snes", "emulators/retroarch"])
def test_missing_configured_destinations_are_errors(installed, relative):
    Path(installed.root, relative).rename(Path(installed.root, relative + "-moved"))
    with pytest.raises(retrobat.RetroBatError, match="unavailable"):
        resolve(installed)


@pytest.mark.parametrize("file", ["es_settings.cfg", "es_systems.cfg"])
def test_invalid_config_is_not_success_shaped(installed, file):
    Path(installed.home, file).write_text("<broken>", encoding="utf-8")
    with pytest.raises(retrobat.RetroBatError, match="Cannot read"):
        resolve(installed)


def test_executable_ownership_and_revalidation(tmp_path, installed):
    own = Path(installed.root, "emulators/retroarch/retroarch.exe")
    own.write_bytes(b"fixture")
    assert retrobat.validate_executable(installed.root, installed.id, str(own)) == str(own)
    foreign = tmp_path / "foreign.exe"
    foreign.write_bytes(b"fixture")
    with pytest.raises(retrobat.RetroBatError, match="not owned"):
        retrobat.validate_executable(installed.root, installed.id, str(foreign))
    own.unlink()
    with pytest.raises(retrobat.RetroBatError, match="Missing executable"):
        retrobat.validate_executable(installed.root, installed.id, str(own))


def test_launcher_directory_link_escape(tmp_path, installed):
    local = Path(installed.root) / "emulationstation"
    external = tmp_path / "outside"
    local.rename(external)
    directory_link(local, external)
    with pytest.raises(retrobat.RetroBatError, match="not owned"):
        retrobat.inspect_installation(installed.root)


@pytest.mark.parametrize(("value", "base", "expected"), [
    (r"~\..\roms\snes", r"E:\遊戲 RetroBat\emulationstation", r"E:\遊戲 RetroBat\roms\snes"),
    (r".\..\saves", r"E:\RetroBat\emulationstation", r"E:\RetroBat\saves"),
    (r"F:\External saves", r"E:\RetroBat", r"F:\External saves"),
    (r"\\server\share\saves", r"E:\RetroBat", r"\\server\share\saves"),
    (r"\\server\share", r"E:\RetroBat", r"\\server\share"),
    (r"\\?\E:\long path\saves", r"E:\RetroBat", r"\\?\E:\long path\saves"),
    (r"\\?\UNC\server\share\saves", r"E:\RetroBat", r"\\?\UNC\server\share\saves"),
    ("F:/External saves", r"E:\RetroBat", r"F:\External saves"),
    (r"\saves", r"E:\RetroBat", r"E:\saves"),
    (r"%HOME%\..\roms\100% game", r"E:\RetroBat\emulationstation", r"E:\RetroBat\roms\100% game"),
])
def test_windows_path_semantics(value, base, expected):
    assert retrobat.resolve_path(value, base, windows=True, home=base) == expected


def test_drive_relative_path_rejected():
    with pytest.raises(retrobat.RetroBatError, match="Drive-relative"):
        retrobat.resolve_path("E:saves", r"C:\RetroBat", windows=True)


@pytest.mark.parametrize("value", [
    r"C:\saves\CON", r"C:\saves\NUL.srm", r"C:\saves\COM1.txt",
    r"C:\saves\name.", r"C:\saves\name ", r"C:\saves\game.srm:stream",
    r"C:\saves\*.srm", "\\\\server", r"\\.\PhysicalDrive0", r"\\?\GLOBALROOT\Device",
    r"\\?\UNC\server", r"\\?\C:relative", r"1:\saves", "C:\\saves\\bad\0name",
])
def test_windows_invalid_and_device_paths_are_rejected(value):
    with pytest.raises(retrobat.RetroBatError):
        retrobat.resolve_path(value, r"C:\RetroBat", windows=True)


def test_missing_launcher_choices_are_not_inferred_from_inventory(installed):
    Path(installed.home, "es_settings.cfg").write_text("<config/>", encoding="utf-8")
    with pytest.raises(retrobat.RetroBatError, match="embedded configgen"):
        resolve(installed)
    with pytest.raises(retrobat.RetroBatError, match="embedded configgen"):
        resolve(installed, emulator="mednafen")
    assert resolve(installed, emulator="libretro", core="bsnes")["effective"] == {
        "emulator": "libretro", "core": "bsnes"}


def test_empty_overrides_and_arguments_follow_launcher_semantics(installed):
    overrides(installed, [("global.core", "bsnes"), ("snes.core", ""),
                         ('snes["冒険  game.sfc"].core', "")])
    assert resolve(installed, emulator="", core="")["effective"] == {
        "emulator": "libretro", "core": "bsnes"}


def test_crlf_bom_and_uppercase_override_filename(installed):
    cfg = Path(installed.root, "emulationstation/emulatorLauncher.cfg")
    cfg.write_bytes(b"\xef\xbb\xbf# comment\r\nhome=.\\.emulationstation\r\n")
    overrides(installed, [("snes.emulator", "snes9x"), ("snes.core", "standalone")])
    Path(installed.home, "ES_SYSTEMS_USER.CFG").write_bytes(
        b'\xef\xbb\xbf<systemList>\r\n<system><name>snes</name><emulators>'
        b'<emulator name="snes9x"/></emulators></system>\r\n</systemList>')
    assert resolve(installed)["effective"] == {"emulator": "snes9x", "core": "standalone"}


def test_relative_installpath_cannot_depend_on_current_directory(installed):
    cfg = Path(installed.root, "emulationstation/emulatorLauncher.cfg")
    with cfg.open("a", encoding="utf-8") as file:
        file.write("\ninstallpath=.\n")
    with pytest.raises(retrobat.RetroBatError, match="launch CWD"):
        resolve(installed)


def test_literal_percent_paths_and_frontend_media_home(installed):
    root = Path(installed.root)
    saves = root / "100% saves"
    saves.mkdir()
    cfg = root / "emulationstation/emulatorLauncher.cfg"
    with cfg.open("a", encoding="utf-8") as file:
        file.write(f"\nsaves={saves}\n")
    (root / "roms/snes/gamelist.xml").write_text(
        '<gameList><game><path>./冒険 #= game.sfc</path>'
        '<image>%HOME%/images/封面.png</image></game></gameList>', encoding="utf-8")
    result = resolve(installed)
    assert result["installation"]["paths"]["saves"] == str(saves)
    assert result["media"]["image"] == str(root / "emulationstation/images/封面.png")


def test_effective_emulator_inventory_with_absolute_installpath(tmp_path, installed):
    relocated = tmp_path / "Relocated runtime"
    local = relocated / "emulationstation"
    local.mkdir(parents=True)
    for name in ("roms", "bios", "saves", "screenshots", "system/emulators/retroarch"):
        (relocated / name).mkdir(parents=True)
    cfg = Path(installed.root, "emulationstation/emulatorLauncher.cfg")
    cfg.write_text(f"installpath={local}\nhome={installed.home}\n", encoding="utf-8")
    result = resolve(installed)
    assert result["installation"]["paths"]["emulators"] == str(relocated / "system/emulators")
    assert result["emulator_folder"] == str(relocated / "system/emulators/retroarch")


@pytest.mark.parametrize("rom", ["", "../outside.sfc", "bad\0name.sfc"])
def test_invalid_rom_paths_never_resolve(installed, rom):
    Path(installed.root, "roms/outside.sfc").write_bytes(b"fixture")
    with pytest.raises(retrobat.RetroBatError):
        retrobat.resolve_game(installed.root, installed.id, "snes", rom)


def test_replacement_during_resolution_requires_new_selection(monkeypatch, installed):
    read_settings = retrobat._settings

    def replace_after_read(path):
        settings = read_settings(path)
        root = Path(installed.root)
        root.rename(root.with_name("Original"))
        installation(root)
        return settings

    monkeypatch.setattr(retrobat, "_settings", replace_after_read)
    with pytest.raises(retrobat.RetroBatError, match="replaced"):
        resolve(installed)


async def test_sharing_violation_is_an_explicit_rpc_error(monkeypatch, installed):
    from ludo_app.backend import LudoBackend
    original = Path.stat
    locked = Path(installed.root, "emulators/retroarch")

    def sharing_violation(path, *args, **kwargs):
        if path == locked:
            raise PermissionError("Windows sharing violation")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", sharing_violation)
    result = await object.__new__(LudoBackend).resolve_retrobat_game(
        installed.root, installed.id, "snes", "冒険 #= game.sfc")
    assert result["status"] == "error" and "sharing violation" in result["message"]


@pytest.mark.parametrize("identifier", [None, ""])
async def test_rpc_requires_explicit_selection(installed, identifier):
    from ludo_app.backend import LudoBackend
    backend = object.__new__(LudoBackend)
    result = await backend.resolve_retrobat_game(installed.root, identifier, "snes", "missing.sfc")
    assert result["status"] == "error" and "installation ID" in result["message"]
    result = await backend.validate_retrobat_executable(installed.root, identifier, installed.launcher)
    assert result["status"] == "error" and "installation ID" in result["message"]


@pytest.mark.parametrize("roots", [None, "C:\\RetroBat", [None], [""], ["bad\0path"]])
async def test_invalid_discovery_roots_report_errors(roots):
    from ludo_app.backend import LudoBackend
    result = await object.__new__(LudoBackend).discover_retrobat_installations(roots)
    assert result.get("status") == "error" or result["errors"]


def test_logical_drive_enumeration(monkeypatch):
    monkeypatch.setattr(retrobat, "os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(
        kernel32=SimpleNamespace(GetLogicalDrives=lambda: (1 << 2) | (1 << 4))), raising=False)
    assert retrobat.windows_drives() == [Path("C:\\"), Path("E:\\")]
    monkeypatch.setattr(ctypes.windll.kernel32, "GetLogicalDrives", lambda: 0)
    with pytest.raises(retrobat.RetroBatError, match="enumerate"):
        retrobat.windows_drives()


def test_windows_volume_identity_and_unavailable_volume(monkeypatch, tmp_path):
    def get_path(path, buffer, size):
        buffer.value = "E:\\"
        return 1

    def get_information(volume, name, size, serial, *unused):
        assert volume == "E:\\"
        ctypes.cast(serial, ctypes.POINTER(ctypes.c_ulong)).contents.value = 1234
        return 1

    kernel = SimpleNamespace(GetVolumePathNameW=get_path, GetVolumeInformationW=get_information)
    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(kernel32=kernel), raising=False)
    monkeypatch.setattr(retrobat, "os", SimpleNamespace(name="nt"))
    assert retrobat._volume_identity(tmp_path) == "1234"
    monkeypatch.setattr(kernel, "GetVolumeInformationW", lambda *args: 0)
    with pytest.raises(retrobat.RetroBatError, match="volume"):
        retrobat._volume_identity(tmp_path)


async def test_shared_backend_rpc_errors_and_selection(installed):
    from ludo_app.backend import LudoBackend
    backend = object.__new__(LudoBackend)
    result = await backend.discover_retrobat_installations([installed.root])
    assert result["selection_required"] and result["installations"]
    result = await backend.resolve_retrobat_game(
        installed.root, installed.id, "snes", "冒険 #= game.sfc")
    assert result["status"] == "ok"
    result = await backend.resolve_retrobat_game(installed.root, "wrong", "snes", "missing.sfc")
    assert result["status"] == "error" and "moved" in result["message"]
    result = await backend.validate_retrobat_executable(installed.root, installed.id, installed.launcher)
    assert result["status"] == "ok"
    result = await backend.validate_retrobat_executable(installed.root, installed.id, "relative.exe")
    assert result["status"] == "error"
