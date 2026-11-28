"""Read-only discovery against versioned source fixtures and synthetic overrides."""
import ctypes
from dataclasses import asdict
import os
from pathlib import Path
import shutil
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
    for name, value in entries:
        ET.SubElement(config, "string", name=name, value=value)
    ET.ElementTree(config).write(Path(installed.home) / "es_settings.cfg", encoding="utf-8")


def snapshot(root):
    return {str(p.relative_to(root)): (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
            for p in root.rglob("*")}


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


def test_emulator_choice_uses_its_own_default_core(installed):
    Path(installed.root, "emulators/mednafen").mkdir()
    overrides(installed, [("snes.emulator", "mednafen")])
    effective = resolve(installed)["effective"]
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


def test_literal_percent_unicode_and_crlf_launcher_paths(tmp_path, installed):
    saves = tmp_path / "Saves 東京 50% complete 100%"
    saves.mkdir()
    config = Path(installed.root, "emulationstation/emulatorLauncher.cfg")
    config.write_bytes(config.read_bytes() + f'\r\nsaves="{saves}"\r\n'.encode("utf-8"))
    before = snapshot(tmp_path)
    assert resolve(installed)["installation"]["paths"]["saves"] == str(saves)
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("rom", ["", ".", "../snes", "../outside.sfc"])
def test_rom_resolution_requires_an_entry_below_the_system(installed, rom):
    with pytest.raises(retrobat.RetroBatError, match="ROM is unavailable"):
        retrobat.resolve_game(installed.root, installed.id, "snes", rom)


def test_directory_games_remain_resolvable(installed):
    game = Path(installed.root, "roms/snes/folder-game")
    game.mkdir()
    assert retrobat.resolve_game(installed.root, installed.id, "snes", game.name)["rom"] == str(game)


def test_user_system_inventory_default_and_ambiguous_overrides(installed):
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


def test_launcher_symlink_escape(tmp_path, installed):
    external = tmp_path / "outside.exe"
    external.write_bytes(b"fixture")
    launcher = Path(installed.launcher)
    launcher.unlink()
    try:
        launcher.symlink_to(external)
    except OSError as exc:
        # Windows junctions require directories; exercise the same ownership
        # boundary with a directory junction when file symlinks are unavailable.
        if os.name != "nt" or getattr(exc, "winerror", None) != 1314:
            raise
        import subprocess
        outside = tmp_path / "outside"
        outside.mkdir()
        (outside / "emulatorLauncher.exe").write_bytes(b"fixture")
        local = Path(installed.root) / "emulationstation"
        moved = local.with_name("original-emulationstation")
        local.rename(moved)
        try:
            subprocess.run(["cmd", "/c", "mklink", "/J", str(local), str(outside)],
                           check=True, capture_output=True)
            with pytest.raises(retrobat.RetroBatError, match="not owned"):
                retrobat.inspect_installation(installed.root)
        finally:
            if local.exists():
                local.rmdir()
            moved.rename(local)
        return
    with pytest.raises(retrobat.RetroBatError, match="not owned"):
        retrobat.inspect_installation(installed.root)


@pytest.mark.parametrize(("value", "base", "expected"), [
    (r"~\..\roms\snes", r"E:\遊戲 RetroBat\emulationstation", r"E:\遊戲 RetroBat\roms\snes"),
    (r".\..\saves", r"E:\RetroBat\emulationstation", r"E:\RetroBat\saves"),
    (r"F:\External saves", r"E:\RetroBat", r"F:\External saves"),
    (r"\\server\share\saves", r"E:\RetroBat", r"\\server\share\saves"),
    (r"\saves", r"E:\RetroBat", r"E:\saves"),
    (r"\\?\E:\長い道\50%\saves", r"E:\RetroBat", r"\\?\E:\長い道\50%\saves"),
    (r"\\?\UNC\server\share\saves", r"E:\RetroBat", r"\\?\UNC\server\share\saves"),
    (r"50% complete 100%\%50%", r"E:\RetroBat", r"E:\RetroBat\50% complete 100%\%50%"),
])
def test_windows_path_semantics(value, base, expected):
    assert retrobat.resolve_path(value, base, windows=True) == expected


def test_drive_relative_path_rejected():
    with pytest.raises(retrobat.RetroBatError, match="Drive-relative"):
        retrobat.resolve_path("E:saves", r"C:\RetroBat", windows=True)


def test_unexpanded_environment_path_is_not_a_discovered_destination():
    with pytest.raises(retrobat.RetroBatError, match="Unresolved"):
        retrobat.resolve_path(r"%USERPROFILE%\saves", r"C:\RetroBat", windows=True)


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
