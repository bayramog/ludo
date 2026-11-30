import base64
import asyncio
from dataclasses import replace
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
from unittest import mock

import pytest

from ludo_app.backend import LudoBackend
from ludo_app.host import HostProfile
from romm_sync_engine import retrobat_launcher as retrobat

FIXTURES = Path(__file__).parent / "fixtures" / "retrobat"


@pytest.fixture
def installation(tmp_path):
    root = tmp_path / "RetroBat arşivi %50 & space"
    home = root / "emulationstation"
    settings = home / ".emulationstation"
    settings.mkdir(parents=True)
    for name in ("emulatorLauncher.cfg", "es_systems.cfg"):
        shutil.copyfile(FIXTURES / "8.3.1" / ("es_systems-launcher.cfg" if name == "es_systems.cfg" else name),
                        (home if name == "emulatorLauncher.cfg" else settings) / name)
    (home / "emulatorLauncher.exe").write_bytes(b"fixture only")
    rom = root / "roms" / "snes" / 'Game öğ & $(whoami); %PATH%.sfc'
    rom.parent.mkdir(parents=True)
    rom.write_bytes(b"fixture ROM")
    gameinfo = tmp_path / "game info öğ.xml"
    shutil.copyfile(FIXTURES / "8.3.1" / "gameinfo.xml", gameinfo)
    context = retrobat.LaunchContext(
        system="snes", emulator="libretro", core="bsnes", rom=str(rom),
        gameinfo=str(gameinfo), systems_file=str(settings / "es_systems.cfg"),
        controllers=(retrobat.Controller(
            player=2, index=3, guid="030000005e040000ea02000000007801",
            name='Pad öğ & "quoted" %PATH%', nbbuttons=11, nbhats=1, nbaxes=6,
            path=r"\\?\HID#VID_045E&PID_02EA"),))
    return root, context


def context_dict(context):
    from dataclasses import asdict
    data = asdict(context)
    data["controllers"] = list(data["controllers"])
    return data


def wait_for_exit(launcher, launch_id=None):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        status = launcher.status(launch_id)
        if status.get("state") == "exited":
            return status
        time.sleep(0.02)
    pytest.fail("Owned RetroBat child did not exit")


@pytest.fixture
def portable_spawn(monkeypatch, tmp_path):
    original = subprocess.Popen
    probe = tmp_path / "received.json"
    monkeypatch.setenv("LUDO_RETROBAT_PROBE", str(probe))
    monkeypatch.setattr(retrobat.platform, "system", lambda: "Windows")

    def spawn(argv, **kwargs):
        return original([sys.executable, str(FIXTURES / "launcher_probe.py"), *argv[1:]],
                        **kwargs)

    spy = mock.Mock(side_effect=spawn)
    monkeypatch.setattr(retrobat.subprocess, "Popen", spy)
    return spy, probe


def test_exact_frontend_argv_and_working_directory(installation):
    root, context = installation
    command = retrobat.build_launch_command(root, context)
    assert command.cwd == root / "emulationstation"
    assert list(command.argv) == [
        str(command.cwd / "emulatorLauncher.exe"), "-gameinfo", context.gameinfo,
        "-p2index", "3", "-p2guid", context.controllers[0].guid,
        "-p2name", context.controllers[0].name, "-p2nbbuttons", "11",
        "-p2nbhats", "1", "-p2nbaxes", "6", "-p2path", context.controllers[0].path,
        "-system", "snes", "-emulator", "libretro", "-core", "bsnes", "-rom", context.rom,
    ]


@pytest.mark.parametrize("change", [
    {"core": "not-a-core"}, {"emulator": "windows"},
    {"system": "pico8", "core": "fake08"}, {"system": "unknown"},
    {"system": "-updatestores"}, {"gameinfo": "relative.xml"},
    {"rom": "relative.sfc"}, {"rom": "invalid\0.sfc"},
])
def test_invalid_context_is_actionable_before_spawn(installation, change):
    root, context = installation
    with pytest.raises(ValueError, match="RetroBat|Selected"):
        retrobat.build_launch_command(root, replace(context, **change))


@pytest.mark.parametrize("change", [
    {"player": 10}, {"player": True}, {"index": -1}, {"guid": "not-an-SDL-guid"},
    {"name": "-system"}, {"nbbuttons": "11"},
])
def test_invalid_controller_cannot_become_launcher_options(installation, change):
    root, context = installation
    with pytest.raises(ValueError, match="RetroBat"):
        retrobat.build_launch_command(
            root, replace(context, controllers=(replace(context.controllers[0], **change),)))


def test_duplicate_players_rejected(installation):
    root, context = installation
    with pytest.raises(ValueError, match="Duplicate"):
        retrobat.build_launch_command(root, replace(context, controllers=context.controllers * 2))


def test_gameinfo_is_not_whole_gamelist(installation):
    root, context = installation
    Path(context.gameinfo).write_text("<gameList><game/><game/></gameList>", encoding="utf-8")
    with pytest.raises(ValueError, match="exactly one"):
        retrobat.build_launch_command(root, context)


def test_effective_override_file_is_used_without_rewriting(installation):
    root, context = installation
    override = Path(context.systems_file).with_name("es_systems_user.cfg")
    override.write_text(
        '<systemList><system><name>snes</name>'
        '<emulators><emulator name="libretro"><cores><core>bsnes</core></cores>'
        '</emulator></emulators></system></systemList>', encoding="utf-8")
    command = retrobat.build_launch_command(root, replace(context, systems_file=str(override)))
    assert command.argv[command.argv.index("-core") + 1] == "bsnes"
    with pytest.raises(ValueError, match="core"):
        retrobat.build_launch_command(
            root, replace(context, systems_file=str(override), core="snes9x"))


@pytest.mark.parametrize("missing", ["root", "launcher", "config", "rom"])
def test_moved_or_missing_selection_never_falls_back(installation, missing):
    root, context = installation
    if missing == "root":
        root.rename(root.with_name("moved"))
    else:
        target = {"launcher": root / "emulationstation" / "emulatorLauncher.exe",
                  "config": root / "emulationstation" / "emulatorLauncher.cfg",
                  "rom": Path(context.rom)}[missing]
        target.unlink()
    with pytest.raises(FileNotFoundError):
        retrobat.build_launch_command(root, context)


def test_launcher_config_cannot_select_another_frontend_home(installation, tmp_path):
    root, context = installation
    (root / "emulationstation" / "emulatorLauncher.cfg").write_text(
        f"home={tmp_path}", encoding="utf-8")
    with pytest.raises(ValueError, match="launcher home"):
        retrobat.build_launch_command(root, context)


def test_external_systems_file_rejected(installation, tmp_path):
    root, context = installation
    external = tmp_path / "es_systems.cfg"
    shutil.copyfile(context.systems_file, external)
    with pytest.raises(ValueError, match="selected installation"):
        retrobat.build_launch_command(root, replace(context, systems_file=str(external)))


@pytest.mark.parametrize("kind", ["file", "playlist", "disc", "directory"])
def test_portable_child_receives_literal_argv_without_output_backpressure(
        installation, portable_spawn, kind):
    root, context = installation
    if kind != "file":
        folder = Path(context.rom).parent / "Game multi öğ"
        folder.mkdir()
        target = folder if kind == "directory" else folder / (
            "Game.m3u" if kind == "playlist" else "Disc 2.cue")
        if target != folder:
            target.write_text("fixture", encoding="utf-8")
        context = replace(context, system="ps3" if kind == "directory" else "psx",
                          emulator="rpcs3" if kind == "directory" else "duckstation",
                          core="", rom=str(target))
    _, probe = portable_spawn
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    launcher = retrobat.RetroBatLauncher(root)
    status = launcher.launch(context)
    status = wait_for_exit(launcher, status["launch_id"])
    received = json.loads(probe.read_text(encoding="utf-8"))
    assert received == {"argv": list(retrobat.build_launch_command(root, context).argv[1:]),
                        "cwd": str(root / "emulationstation")}
    assert status["success"] and status["exit_code"] == 0
    assert before == {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize("delay", ["0", "0.8"])
def test_early_and_late_failures_remain_observable(
        installation, portable_spawn, monkeypatch, delay):
    root, context = installation
    monkeypatch.setenv("LUDO_RETROBAT_PROBE_EXIT", "23")
    monkeypatch.setenv("LUDO_RETROBAT_PROBE_DELAY", delay)
    launcher = retrobat.RetroBatLauncher(root)
    first = launcher.launch(context)
    if delay == "0.8":
        assert first["state"] == "running" and first["exit_code"] is None
        with pytest.raises(RuntimeError, match="already owned"):
            launcher.launch(context)
    status = wait_for_exit(launcher, first["launch_id"])
    assert not status["success"] and status["exit_code"] == 23
    assert "BIOS" in status["message"] and "controller" in status["message"]
    assert not launcher.status("unrelated-process")["success"]


def test_spawn_error_is_actionable(installation, monkeypatch):
    root, context = installation
    monkeypatch.setattr(retrobat.platform, "system", lambda: "Windows")
    with mock.patch.object(retrobat.subprocess, "Popen", side_effect=PermissionError("denied")):
        launcher = retrobat.RetroBatLauncher(root)
        with pytest.raises(RuntimeError, match="permissions"):
            launcher.launch(context)
        assert not launcher.status()["success"]


def test_linux_launcher_is_not_redirected(installation, monkeypatch):
    root, context = installation
    monkeypatch.setattr(retrobat.platform, "system", lambda: "Linux")
    with pytest.raises(RuntimeError, match="requires Windows"):
        retrobat.RetroBatLauncher(root).launch(context)


if sys.platform == "win32":
    @pytest.mark.parametrize("kind", ["file", "playlist", "directory"])
    def test_native_windows_executable_argv(installation, monkeypatch, tmp_path, kind):
        root, context = installation
        if kind != "file":
            target = Path(context.rom).parent / "Directory öğ & %PATH%"
            target.mkdir()
            if kind == "playlist":
                target = target / "Game discs öğ.m3u"
                target.write_text("Disc 1.cue\nDisc 2.cue\n", encoding="utf-8")
            context = replace(context, rom=str(target),
                              system="psx" if kind == "playlist" else "ps3",
                              emulator="duckstation" if kind == "playlist" else "rpcs3", core="")
        compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        executable = root / "emulationstation" / "emulatorLauncher.exe"
        subprocess.run([str(compiler), "/nologo", f"/out:{executable}",
                        str(FIXTURES / "LauncherProbe.cs")], check=True, capture_output=True)
        probe = tmp_path / "native-argv.txt"
        monkeypatch.setenv("LUDO_RETROBAT_PROBE", str(probe))
        launcher = retrobat.RetroBatLauncher(root)
        status = wait_for_exit(launcher, launcher.launch(context)["launch_id"])
        lines = [base64.b64decode(line).decode("utf-8")
                 for line in probe.read_text(encoding="utf-8").splitlines()]
        assert lines == [str(root / "emulationstation"),
                         *retrobat.build_launch_command(root, context).argv[1:]]
        assert status["success"] and status["exit_code"] == 0


@pytest.fixture
def backend(installation, tmp_path):
    root, context = installation
    b = LudoBackend(host=HostProfile("1", "-fixture", tmp_path, "desktop", root))
    b._available_games = [{
        "rom_id": 16, "name": "Game", "platform_slug": "snes",
        "is_downloaded": True, "local_path": context.rom,
    }]
    b._retroarch = mock.Mock()
    b._pre_launch_sync = mock.AsyncMock()
    yield b
    b._rpc_executor.shutdown(wait=True)


async def test_shared_backend_dispatches_without_retroarch_side_effects(
        backend, installation, portable_spawn):
    _, context = installation
    status = await backend.launch_game(16, retrobat_context=context_dict(context))
    status = wait_for_exit(backend._retrobat_launcher, status["launch_id"])
    assert status["success"]
    assert await backend.get_retrobat_launch_status(status["launch_id"]) == status
    backend._retroarch.launch_game.assert_not_called()
    backend._pre_launch_sync.assert_not_called()


async def test_selected_retrobat_without_context_does_not_fallback(backend):
    result = await backend.launch_game(16)
    assert not result["success"] and "context" in result["message"]
    backend._retroarch.launch_game.assert_not_called()


async def test_context_cannot_launch_another_game(backend, installation, tmp_path):
    _, context = installation
    unrelated = tmp_path / "Other.sfc"
    unrelated.write_bytes(b"fixture")
    result = await backend.launch_game(
        16, retrobat_context=context_dict(replace(context, rom=str(unrelated))))
    assert not result["success"] and "downloaded game" in result["message"]


async def test_backend_preserves_directory_rom(backend, installation, portable_spawn):
    root, context = installation
    folder = root / "roms" / "ps3" / "Directory game öğ"
    folder.mkdir(parents=True)
    backend._available_games[0].update(local_path=str(folder), platform_slug="ps3")
    context = replace(context, rom=str(folder), system="ps3", emulator="rpcs3", core="")
    status = await backend.launch_game(16, retrobat_context=context_dict(context))
    assert wait_for_exit(backend._retrobat_launcher, status["launch_id"])["success"]


async def test_backend_rejects_wrong_explicit_disc(backend, installation):
    root, context = installation
    folder = root / "roms" / "psx" / "Multi disc"
    folder.mkdir(parents=True)
    for name in ("Disc 1.cue", "Disc 2.cue"):
        (folder / name).write_text("FILE fixture.bin BINARY\n", encoding="utf-8")
    backend._available_games[0].update(local_path=str(folder), platform_slug="psx")
    context = replace(context, rom=str(folder / "Disc 1.cue"),
                      system="psx", emulator="duckstation", core="")
    result = await backend.launch_game(16, disc="Disc 2.cue",
                                       retrobat_context=context_dict(context))
    assert not result["success"] and "selected disc" in result["message"]


async def test_backend_launches_selected_disc_without_flattening_context(
        backend, installation, portable_spawn):
    root, context = installation
    folder = root / "roms" / "psx" / "Multi disc öğ"
    folder.mkdir(parents=True)
    for name in ("Disc 1.cue", "Disc 2.cue"):
        (folder / name).write_text("FILE fixture.bin BINARY\n", encoding="utf-8")
    backend._available_games[0].update(local_path=str(folder), platform_slug="psx")
    target = folder / "Disc 2.cue"
    context = replace(context, rom=str(target), system="psx", emulator="duckstation", core="")
    result = await backend.launch_game(
        16, disc=target.name, retrobat_context=context_dict(context))
    assert wait_for_exit(backend._retrobat_launcher, result["launch_id"])["success"]
    _, probe = portable_spawn
    received = json.loads(probe.read_text(encoding="utf-8"))
    assert received["argv"][-8:] == [
        "-system", "psx", "-emulator", "duckstation", "-core", "", "-rom", str(target),
    ]


def test_owned_exit_history_is_not_overwritten(installation, portable_spawn):
    root, context = installation
    launcher = retrobat.RetroBatLauncher(root)
    first = launcher.launch(context)
    first = wait_for_exit(launcher, first["launch_id"])
    second = launcher.launch(replace(context, core="snes9x"))
    wait_for_exit(launcher, second["launch_id"])
    assert first["launch_id"] != second["launch_id"]
    assert launcher.status(first["launch_id"]) == first


@pytest.mark.parametrize("change", [
    {"controllers": "quoted command"}, {"extra_flags": ["-updatestores"]},
    {"controllers": [{"player": 1}]},
])
def test_request_rejects_strings_unknown_flags_and_incomplete_players(installation, change):
    _, context = installation
    data = context_dict(context)
    data.update(change)
    with pytest.raises(ValueError, match="RetroBat"):
        retrobat.LaunchContext.from_dict(data)


async def test_shared_launcher_uses_host_capability_not_host_name(
        backend, installation, portable_spawn):
    _, context = installation
    backend._host = replace(backend._host, name="another-shell")
    result = await backend.launch_game(16, retrobat_context=context_dict(context))
    assert wait_for_exit(backend._retrobat_launcher, result["launch_id"])["success"]


async def test_retrobat_resume_is_explicitly_unsupported(backend, installation):
    _, context = installation
    result = await backend.launch_game(16, resume=True, retrobat_context=context_dict(context))
    assert not result["success"] and "resume" in result["message"]


async def test_unselected_host_cannot_accept_retrobat_context(backend, installation):
    _, context = installation
    backend._host = replace(backend._host, retrobat_root=None)
    result = await backend.launch_game(16, retrobat_context=context_dict(context))
    assert not result["success"] and "No RetroBat installation" in result["message"]


@pytest.mark.parametrize("contents", [
    '\ufeff# comment\r\n HOME = ".\\.emulationstation"\r\n',
    'home=wrong\r\n; home=ignored\r\nHoMe=.\\.emulationstation\r\n',
    '# Default home is .emulationstation\r\n',
    'home=wrong\r\nhome=\r\n',
])
def test_launcher_config_uses_frontend_case_quotes_crlf_and_defaults(installation, contents):
    root, context = installation
    (root / "emulationstation" / "emulatorLauncher.cfg").write_bytes(contents.encode("utf-8"))
    assert retrobat.build_launch_command(root, context).cwd == root / "emulationstation"


def test_launcher_installpath_cannot_redirect_configuration(installation, tmp_path):
    root, context = installation
    (root / "emulationstation" / "emulatorLauncher.cfg").write_text(
        f'home=.\\.emulationstation\nINSTALLPATH="{tmp_path}"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="installpath"):
        retrobat.build_launch_command(root, context)


def test_case_variant_effective_filename(installation):
    root, context = installation
    systems = Path(context.systems_file)
    renamed = systems.with_name("ES_SYSTEMS_USER.CFG")
    systems.rename(renamed)
    command = retrobat.build_launch_command(root, replace(context, systems_file=str(renamed)))
    assert command.argv[-1] == context.rom


def test_decomp_extension_cannot_override_hardware_runtime(installation):
    root, context = installation
    rom = Path(context.rom).with_suffix(".decomp")
    rom.write_bytes(b"fixture")
    with pytest.raises(ValueError, match="hardware-emulation"):
        retrobat.build_launch_command(root, replace(context, rom=str(rom)))


def test_one_sdl_device_cannot_be_assigned_twice(installation):
    root, context = installation
    with pytest.raises(ValueError, match="controller index"):
        retrobat.build_launch_command(root, replace(
            context, controllers=(*context.controllers, replace(context.controllers[0], player=1))))


async def test_symlink_cannot_escape_downloaded_directory(backend, installation, tmp_path):
    _, context = installation
    folder = Path(context.rom).parent
    outside_dir = tmp_path / "Other game"
    outside_dir.mkdir()
    outside = outside_dir / "other.sfc"
    outside.write_bytes(b"fixture")
    link = folder / "Escaped game"
    if sys.platform == "win32":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside_dir)],
                       check=True, capture_output=True)
    else:
        link.symlink_to(outside_dir, target_is_directory=True)
    target = link / outside.name
    backend._available_games[0]["local_path"] = str(folder)
    result = await backend.launch_game(
        16, retrobat_context=context_dict(replace(context, rom=str(target))))
    assert not result["success"] and "downloaded game" in result["message"]


@pytest.mark.parametrize("kind", ["systems", "gameinfo"])
async def test_malformed_frontend_xml_is_reported_before_spawn(
        backend, installation, portable_spawn, kind):
    _, context = installation
    path = Path(context.systems_file if kind == "systems" else context.gameinfo)
    path.write_text("<broken", encoding="utf-8")
    with mock.patch.object(retrobat.subprocess, "Popen") as spawn:
        result = await backend.launch_game(16, retrobat_context=context_dict(context))
    assert not result["success"] and "unclosed token" in result["message"]
    spawn.assert_not_called()


async def test_locked_launcher_config_is_actionable_before_spawn(
        backend, installation, portable_spawn):
    _, context = installation
    with mock.patch.object(Path, "read_text", side_effect=PermissionError(
            13, "sharing violation", "emulatorLauncher.cfg")), \
            mock.patch.object(retrobat.subprocess, "Popen") as spawn:
        result = await backend.launch_game(16, retrobat_context=context_dict(context))
    assert not result["success"] and "sharing violation" in result["message"]
    spawn.assert_not_called()


async def test_concurrent_requests_start_only_one_owned_launcher(
        backend, installation, portable_spawn, monkeypatch):
    _, context = installation
    monkeypatch.setenv("LUDO_RETROBAT_PROBE_DELAY", "1")
    requests = await asyncio.gather(*[
        backend.launch_game(16, retrobat_context=context_dict(context)) for _ in range(2)])
    started = [r for r in requests if r["success"]]
    rejected = [r for r in requests if not r["success"]]
    assert len(started) == len(rejected) == 1
    assert "already owned" in rejected[0]["message"]
    assert wait_for_exit(backend._retrobat_launcher, started[0]["launch_id"])["success"]


async def test_unloading_backend_cannot_start_launcher(backend, installation):
    _, context = installation
    backend._rpc_closed = True
    with mock.patch.object(retrobat.subprocess, "Popen") as spawn:
        result = await backend.launch_game(16, retrobat_context=context_dict(context))
    assert not result["success"] and "unloading" in result["message"]
    spawn.assert_not_called()


def test_observation_failure_is_retryable_without_losing_owned_exit(
        installation, portable_spawn, monkeypatch):
    root, context = installation
    monkeypatch.setenv("LUDO_RETROBAT_PROBE_DELAY", "0.8")
    launcher = retrobat.RetroBatLauncher(root)
    started = launcher.launch(context)
    process = launcher._process
    with mock.patch.object(process, "poll", side_effect=OSError("observation unavailable")):
        status = launcher.status(started["launch_id"])
    assert not status["success"] and status["state"] == "observation_failed"
    assert "observation unavailable" in status["message"]
    assert wait_for_exit(launcher, started["launch_id"])["exit_code"] == 0


@pytest.mark.parametrize("name", ["CON.sfc", "aux.sfc", "game.sfc:stream", "Game ."])
def test_windows_reserved_names_and_streams_do_not_reach_launcher(
        installation, portable_spawn, name):
    root, context = installation
    rom = Path(context.rom).with_name(name)
    with pytest.raises(ValueError, match="Invalid RetroBat ROM"):
        retrobat.build_launch_command(root, replace(context, rom=str(rom)))


async def test_cancelled_request_during_filesystem_validation_cannot_spawn(
        backend, installation, portable_spawn):
    _, context = installation
    validating = threading.Event()
    release = threading.Event()
    original = retrobat.build_launch_command

    def blocked_validation(*args):
        validating.set()
        assert release.wait(5), "Test did not release filesystem validation"
        return original(*args)

    spy, _ = portable_spawn
    with mock.patch.object(retrobat, "build_launch_command", side_effect=blocked_validation):
        request = asyncio.create_task(
            backend.launch_game(16, retrobat_context=context_dict(context)))
        try:
            assert await asyncio.to_thread(validating.wait, 5)
            request.cancel()
            with pytest.raises(asyncio.CancelledError):
                await request
        finally:
            release.set()
            await asyncio.to_thread(backend._rpc_executor.shutdown, wait=True)
    spy.assert_not_called()


def test_long_rom_path_survives_real_child_argument_transport(installation, portable_spawn):
    root, context = installation
    folder = Path(context.rom).parent
    for _ in range(5):
        folder /= "Long directory name with spaces 0123456789"
    folder.mkdir(parents=True)
    target = folder / "Game.sfc"
    target.write_bytes(b"fixture")
    context = replace(context, rom=str(target))
    _, probe = portable_spawn
    launcher = retrobat.RetroBatLauncher(root)
    assert wait_for_exit(launcher, launcher.launch(context)["launch_id"])["success"]
    received = json.loads(probe.read_text(encoding="utf-8"))
    assert received["argv"][-1] == str(target)
    assert len(str(target)) > 260


def test_linked_frontend_cannot_escape_selected_installation(installation, tmp_path):
    root, context = installation
    home = root / "emulationstation"
    outside = tmp_path / "Other installation"
    home.rename(outside)
    if sys.platform == "win32":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(home), str(outside)],
                       check=True, capture_output=True)
    else:
        home.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="selected installation"):
        retrobat.build_launch_command(root, context)


def test_wrong_systems_xml_schema_cannot_validate_runtime(installation):
    root, context = installation
    systems = Path(context.systems_file)
    systems.write_text(
        systems.read_text(encoding="utf-8").replace("systemList", "gameList"), encoding="utf-8")
    with pytest.raises(ValueError, match="systemList"):
        retrobat.build_launch_command(root, context)
