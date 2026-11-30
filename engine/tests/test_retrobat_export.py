"""Portable RetroBat adapter integration; runs directly, not through pytest."""
from io import BytesIO
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image
from romm_sync_engine import retrobat_export as export
from romm_sync_engine.paths import canonical_fs_path


def png():
    output = BytesIO()
    Image.new("RGB", (3, 3), "red").save(output, "PNG")
    return output.getvalue()


class RetroBatExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ludo-retrobat-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "Custom ROMs 日本"
        self.root.mkdir()
        self.rom = self.root / "Game & Friends.cue"
        self.rom.write_text('FILE "track.bin" BINARY', encoding="utf-8")
        (self.root / "track.bin").write_bytes(b"disc")
        self.exporter = export.RetroBatExporter(self.root, "https://romm.test")
        self.game = export.RetroBatGame(18, self.rom, {
            "id": 18, "name": "Title & <Friends> 日本",
            "summary": "Description & <markup>",
            "metadatum": {"genres": ["Adventure"], "developers": [{"name": "Studio"}],
                          "publishers": ["Publisher"], "first_release_date": 946684800,
                          "total_rating": 87.5, "player_count": "1-4"},
            "rom_user": {"is_favorite": True, "play_count": 999},
        }, {"image": png()})
        self.frontend_guard = export.frontend_running
        guard = patch.object(export, "frontend_running", return_value=False)
        guard.start()
        self.addCleanup(guard.stop)

    def apply(self):
        preview = self.exporter.preview([self.game])
        return self.exporter.apply([self.game], preview["token"])

    def node(self):
        return ET.fromstring(self.exporter.gamelist.read_bytes()).find("game")

    def edit(self, callback):
        tree = ET.fromstring(self.exporter.gamelist.read_bytes())
        callback(tree.find("game"))
        self.exporter.gamelist.write_bytes(ET.tostring(tree, encoding="utf-8"))

    def test_titles_metadata_cover_and_xml_escape(self):
        self.apply()
        node = self.node()
        self.assertEqual(node.findtext("name"), self.game.metadata["name"])
        self.assertEqual(node.findtext("desc"), "Description & <markup>")
        self.assertEqual(node.findtext("releasedate"), "20000101T000000")
        self.assertEqual(node.findtext("developer"), "Studio")
        self.assertEqual(node.findtext("publisher"), "Publisher")
        self.assertEqual(node.findtext("genre"), "Adventure")
        self.assertEqual(node.findtext("rating"), "0.875000")
        self.assertEqual(node.findtext("players"), "1-4")
        self.assertIsNone(node.find("favorite"))
        self.assertIsNone(node.find("playcount"))
        self.assertEqual((self.root / node.findtext("image")).read_bytes(), png())

    def test_multifile_exports_one_explicit_entry_and_is_idempotent(self):
        self.apply()
        old = self.exporter.gamelist.read_bytes(), self.exporter.ledger.read_bytes()
        self.assertFalse(self.apply()["changed"])
        self.assertEqual(old, (self.exporter.gamelist.read_bytes(), self.exporter.ledger.read_bytes()))
        self.assertEqual(len(ET.fromstring(old[0]).findall("game")), 1)
        self.assertEqual(self.node().findtext("path"), "./Game & Friends.cue")

    def test_preview_is_read_only_even_when_frontend_open(self):
        with patch.object(export, "frontend_running", return_value=True):
            preview = self.exporter.preview([self.game])
            self.assertTrue(preview["changes"])
            self.assertFalse(self.exporter.state.exists())
            with self.assertRaises(export.ExportConflict):
                self.exporter.apply([self.game], preview["token"])
        self.assertFalse(self.exporter.gamelist.exists())

    def test_existing_user_fields_and_unknown_xml_survive(self):
        fixture = Path(__file__).parent / "fixtures/retrobat/gamelist-user-edits.xml"
        self.exporter.gamelist.write_bytes(fixture.read_bytes().replace(
            b"<!-- Synthetic", b"<?frontend keep?>\n<!-- Synthetic"))
        preview = self.exporter.preview([self.game])
        self.assertEqual({p["field"] for p in preview["preserved"]}, {"name", "image"})
        self.exporter.apply([self.game], preview["token"])
        node = self.node()
        for tag, value in (("name", "My title"), ("favorite", "true"), ("playcount", "8"),
                           ("lastplayed", "20261115T123000"), ("emulator", "custom"),
                           ("image", "./my-cover.png"), ("custom", "mine")):
            self.assertEqual(node.findtext(tag), value)
        self.assertEqual(node.get("id"), "frontend-id")
        self.assertIn(b"<!-- Synthetic", self.exporter.gamelist.read_bytes())
        self.assertIn(b"<?frontend keep?>", self.exporter.gamelist.read_bytes())

    def test_zero_rating_top_level_metadata_and_invalid_xml_character(self):
        self.game.metadata["metadatum"]["total_rating"] = 0
        self.game.metadata["genres"] = ["Top-level genre"]
        self.apply()
        self.assertEqual(self.node().findtext("rating"), "0.000000")
        self.assertEqual(self.node().findtext("genre"), "Top-level genre")
        self.game.metadata["name"] = "Invalid\x00title"
        with self.assertRaises(ValueError):
            self.exporter.preview([self.game])

    def test_user_edits_and_deleted_managed_fields_stay_protected(self):
        self.apply()
        def modify(node):
            node.find("name").text = "User title"
            node.remove(node.find("desc"))
        self.edit(modify)
        self.game.metadata.update(name="New RomM title", summary="New description")
        self.apply()
        self.apply()
        self.assertEqual(self.node().findtext("name"), "User title")
        self.assertIsNone(self.node().find("desc"))

    def test_crlf_metadata_remains_owned_after_xml_reload(self):
        self.game.metadata["summary"] = "First\r\nSecond\rThird"
        self.apply()
        self.assertEqual(self.node().findtext("desc"), "First\nSecond\nThird")
        self.assertFalse(self.apply()["changed"])
        self.game.metadata["summary"] = "Updated\r\ndescription"
        self.apply()
        self.assertEqual(self.node().findtext("desc"), "Updated\ndescription")

    def test_replaced_or_deleted_cover_is_preserved_while_metadata_updates(self):
        self.apply()
        path = self.root / self.node().findtext("image")
        path.write_bytes(b"user artwork")
        self.game.metadata["name"] = "Updated title"
        preview = self.exporter.preview([self.game])
        self.assertIn({"rom_id": 18, "field": "image"}, preview["preserved"])
        self.exporter.apply([self.game], preview["token"])
        self.assertEqual(self.node().findtext("name"), "Updated title")
        self.assertEqual(path.read_bytes(), b"user artwork")
        path.unlink()
        self.game.metadata["name"] = "Another title"
        self.apply()
        self.assertFalse(path.exists())
        self.assertEqual(self.node().findtext("name"), "Another title")

    def test_cover_edit_after_preview_requires_new_review(self):
        self.apply()
        preview = self.exporter.preview([self.game])
        path = self.root / self.node().findtext("image")
        path.write_bytes(b"user artwork")
        with self.assertRaises(export.ExportConflict):
            self.exporter.apply([self.game], preview["token"])
        self.assertEqual(path.read_bytes(), b"user artwork")

    def test_preserved_cover_does_not_install_unused_media(self):
        fixture = Path(__file__).parent / "fixtures/retrobat/gamelist-user-edits.xml"
        self.exporter.gamelist.write_bytes(fixture.read_bytes())
        self.apply()
        self.assertEqual(list((self.exporter.state / "media").iterdir()), [])

    def test_owned_fields_update_and_stable_id_rename_keeps_history(self):
        self.apply()
        self.edit(lambda node: ET.SubElement(node, "favorite").__setattr__("text", "true"))
        renamed = self.root / "Renamed.cue"
        self.rom.rename(renamed)
        self.game.launch_path = renamed
        self.game.metadata["name"] = "Renamed title"
        self.apply()
        self.assertEqual(self.node().findtext("path"), "./Renamed.cue")
        self.assertEqual(self.node().findtext("name"), "Renamed title")
        self.assertEqual(self.node().findtext("favorite"), "true")
        self.assertEqual(len(ET.fromstring(self.exporter.gamelist.read_bytes()).findall("game")), 1)

    def test_user_path_move_and_deletion_are_conflicts_not_duplicates(self):
        self.apply()
        self.edit(lambda node: node.find("path").__setattr__("text", "./User.cue"))
        with self.assertRaises(export.ExportConflict):
            self.exporter.preview([self.game])

    def test_duplicate_ids_and_casefold_paths_rejected(self):
        with self.assertRaises(export.ExportConflict):
            self.exporter.preview([self.game, self.game])
        another = export.RetroBatGame(19, self.rom, {"name": "Other"})
        with self.assertRaises(export.ExportConflict):
            self.exporter.preview([self.game, another])
        self.apply()
        with self.assertRaises(export.ExportConflict):
            self.exporter.preview([another])

    def test_case_insensitive_frontend_duplicate_is_rejected_without_writing(self):
        tree = ET.Element("gameList")
        for name in (self.rom.name, self.rom.name.upper()):
            node = ET.SubElement(tree, "game")
            ET.SubElement(node, "path").text = "./" + name
        original = ET.tostring(tree)
        self.exporter.gamelist.write_bytes(original)
        with self.assertRaises(export.ExportConflict):
            self.exporter.preview([self.game])
        self.assertEqual(self.exporter.gamelist.read_bytes(), original)
        self.assertFalse(self.exporter.state.exists())

    def test_distinct_windows_unicode_names_are_not_casefolded_together(self):
        tree = ET.Element("gameList")
        for name in ("Straße.cue", "STRASSE.cue"):
            node = ET.SubElement(tree, "game")
            ET.SubElement(node, "path").text = "./" + name
        self.exporter.gamelist.write_bytes(ET.tostring(tree))
        self.apply()
        paths = [node.findtext("path") for node in
                 ET.fromstring(self.exporter.gamelist.read_bytes()).findall("game")]
        self.assertIn("./Straße.cue", paths)
        self.assertIn("./STRASSE.cue", paths)
        self.assertEqual(len(paths), 3)

    def test_native_long_launch_path_and_extended_windows_alias(self):
        directory = self.root.joinpath(*(["Long directory for ROM content"] * 12))
        if os.name == "nt":
            directory = Path("\\\\?\\" + str(directory))
        directory.mkdir(parents=True)
        self.game.launch_path = directory / "Game.cue"
        self.game.launch_path.write_text("disc", encoding="utf-8")
        self.apply()
        expected = "./" + "/".join(["Long directory for ROM content"] * 12) + "/Game.cue"
        self.assertEqual(self.node().findtext("path"), expected)
        self.assertFalse(self.apply()["changed"])

    def test_same_id_on_another_server_cannot_take_over(self):
        self.apply()
        other = export.RetroBatExporter(self.root, "https://other-romm.test")
        with self.assertRaises(export.ExportConflict):
            other.preview([self.game])

    def test_absolute_and_home_relative_frontend_paths_do_not_duplicate(self):
        for path in (str(self.rom), f"~/{self.root.name}/{self.rom.name}"):
            tree = ET.Element("gameList")
            node = ET.SubElement(tree, "game")
            ET.SubElement(node, "path").text = path
            self.exporter.gamelist.write_bytes(ET.tostring(tree))
            with patch.dict(os.environ, HOME=self.temp.name, USERPROFILE=self.temp.name):
                self.apply()
            self.assertEqual(len(ET.fromstring(self.exporter.gamelist.read_bytes()).findall("game")), 1)

    def test_concurrent_frontend_write_invalidates_preview(self):
        preview = self.exporter.preview([self.game])
        self.exporter.gamelist.write_bytes(b"<gameList><user>new</user></gameList>")
        with self.assertRaises(export.ExportConflict):
            self.exporter.apply([self.game], preview["token"])
        self.assertIn(b"<user>new</user>", self.exporter.gamelist.read_bytes())

    def test_frontend_starts_during_media_install(self):
        preview = self.exporter.preview([self.game])
        with patch.object(export, "frontend_running", side_effect=[False, True]):
            with self.assertRaises(export.ExportConflict):
                self.exporter.apply([self.game], preview["token"])
        self.assertFalse(self.exporter.gamelist.exists())

    def test_lock_contention_does_not_write(self):
        preview = self.exporter.preview([self.game])
        lock = self.exporter._lock()
        try:
            with self.assertRaises(export.ExportConflict):
                self.exporter.apply([self.game], preview["token"])
        finally:
            lock.release()
        self.assertFalse(self.exporter.gamelist.exists())

    def test_another_process_owns_lock_until_it_exits(self):
        preview = self.exporter.preview([self.game])
        self.exporter.state.mkdir()
        child = subprocess.Popen([
            sys.executable, "-c",
            "import sys; from romm_sync_engine.process_lock import ProcessLock; "
            "lock = ProcessLock(sys.argv[1]); assert lock.acquire(); "
            "print('locked', flush=True); sys.stdin.read(1); lock.release()",
            str(self.exporter.state / "export.lock"),
        ], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(child.stdout.readline().strip(), "locked")
            with self.assertRaises(export.ExportConflict):
                self.exporter.apply([self.game], preview["token"])
            self.assertFalse(self.exporter.gamelist.exists())
            child.stdin.write("x")
            child.stdin.flush()
            self.assertEqual(child.wait(timeout=10), 0)
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=10)
            child.stdin.close()
            child.stdout.close()
        self.assertTrue(self.exporter.apply([self.game], preview["token"])["changed"])

    def test_complete_backup_and_rollback(self):
        original = b'<?xml version="1.0"?><gameList><!--original--></gameList>'
        self.exporter.gamelist.write_bytes(original)
        result = self.apply()
        record = json.loads((self.exporter.state / "backups" / f'{result["backup"]}.json').read_bytes())
        self.assertEqual(export._decode(record["before"][0]), original)
        self.exporter.recover(result["backup"])
        self.assertEqual(self.exporter.gamelist.read_bytes(), original)
        self.assertFalse(self.exporter.ledger.exists())

    def test_failed_second_replace_recovers_exact_original(self):
        original = b"<gameList><!--before--></gameList>"
        self.exporter.gamelist.write_bytes(original)
        atomic = export._atomic
        def fail_ledger(path, data):
            if path == self.exporter.ledger:
                raise PermissionError("simulated Windows sharing violation")
            atomic(path, data)
        with patch.object(export, "_atomic", side_effect=fail_ledger):
            with self.assertRaises(PermissionError):
                self.apply()
        self.assertTrue(self.exporter.pending.exists())
        with self.assertRaises(export.ExportConflict):
            self.exporter.preview([self.game])
        self.exporter.recover()
        self.assertEqual(self.exporter.gamelist.read_bytes(), original)
        self.assertFalse(self.exporter.ledger.exists())
        self.assertFalse(self.exporter.pending.exists())
        self.apply()

    if os.name == "nt":
        def test_native_windows_open_gamelist_refuses_replace_and_recovers(self):
            import ctypes
            from ctypes import wintypes
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            create = kernel.CreateFileW
            create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                               ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
            create.restype = wintypes.HANDLE
            close = kernel.CloseHandle
            close.argtypes = [wintypes.HANDLE]
            close.restype = wintypes.BOOL
            original = b"<gameList><!--Windows open file--></gameList>"
            self.exporter.gamelist.write_bytes(original)
            handle = create(str(self.exporter.gamelist), 0x80000000, 3, None, 3, 0x80, None)
            if handle == ctypes.c_void_p(-1).value:
                raise ctypes.WinError(ctypes.get_last_error())
            try:
                with self.assertRaises(PermissionError):
                    self.apply()
                self.assertEqual(self.exporter.gamelist.read_bytes(), original)
                self.assertTrue(self.exporter.pending.exists())
            finally:
                self.assertTrue(close(handle))
            self.exporter.recover()
            self.assertEqual(self.exporter.gamelist.read_bytes(), original)
            self.apply()

    def test_interrupted_rollback_can_resume_from_pending_journal(self):
        result = self.apply()
        unlink = Path.unlink
        def fail_unlink(path, *args, **kwargs):
            if path == self.exporter.ledger:
                raise PermissionError("interrupted rollback")
            return unlink(path, *args, **kwargs)
        with patch.object(Path, "unlink", fail_unlink):
            with self.assertRaises(PermissionError):
                self.exporter.recover(result["backup"])
        self.assertTrue(self.exporter.pending.exists())
        self.exporter.recover()
        self.assertFalse(self.exporter.gamelist.exists())
        self.assertFalse(self.exporter.ledger.exists())

    def test_process_names_and_permission_errors_are_not_silently_ignored(self):
        process = Mock()
        process.is_running.return_value = True
        process.name.return_value = "EmulationStation.EXE"
        with patch.object(export.psutil, "process_iter", return_value=[process]):
            self.assertTrue(self.frontend_guard())
            process.name.side_effect = export.psutil.AccessDenied(123)
            with self.assertRaises(export.psutil.AccessDenied):
                self.frontend_guard()
            process.name.side_effect = None
            process.is_running.side_effect = export.psutil.AccessDenied(123)
            with self.assertRaises(export.psutil.AccessDenied):
                self.frontend_guard()

    def test_exited_frontend_with_cached_name_does_not_block_export(self):
        process = Mock()
        process.is_running.return_value = False
        process.name.return_value = "EmulationStation.EXE"
        with patch.object(export.psutil, "process_iter", return_value=[process]):
            self.assertFalse(self.frontend_guard())

    def test_frontend_exiting_during_observation_does_not_block_export(self):
        process = Mock()
        process.is_running.return_value = True
        process.name.side_effect = export.psutil.NoSuchProcess(123)
        with patch.object(export.psutil, "process_iter", return_value=[process]):
            self.assertFalse(self.frontend_guard())

    def test_exited_process_with_cached_frontend_name_does_not_block_export(self):
        process = Mock()
        process.is_running.return_value = False
        process.name.return_value = "EmulationStation.EXE"
        with patch.object(export.psutil, "process_iter", return_value=[process]):
            self.assertFalse(self.frontend_guard())
        process.name.assert_not_called()

    def test_native_frontend_process_blocks_export_until_exit(self):
        if os.name == "nt":
            original = Path(os.environ["SystemRoot"]) / "System32" / "ping.exe"
            executable = Path(self.temp.name) / "emulationstation.exe"
            arguments = ["-n", "30", "127.0.0.1"]
        else:
            original = Path("/bin/sleep")
            executable = Path(self.temp.name) / "emulationstation"
            arguments = ["30"]
        shutil.copyfile(original, executable)
        executable.chmod(0o700)
        child = subprocess.Popen([str(executable), *arguments],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            observed = export.psutil.Process(child.pid)
            with patch.object(export, "frontend_running", self.frontend_guard), \
                    patch.object(export.psutil, "process_iter", return_value=[observed]):
                preview = self.exporter.preview([self.game])
                with self.assertRaises(export.ExportConflict):
                    self.exporter.apply([self.game], preview["token"])
                self.assertFalse(self.exporter.gamelist.exists())
                child.terminate()
                child.wait(timeout=10)
                self.assertTrue(self.exporter.apply([self.game], preview["token"])["changed"])
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=10)

    def test_frontend_edit_during_final_recovery_check_is_not_overwritten(self):
        result = self.apply()
        edited = b"<gameList><!--new frontend state--></gameList>"
        def check():
            self.exporter.gamelist.write_bytes(edited)
            return False
        calls = 0
        def frontend():
            nonlocal calls
            calls += 1
            if calls == 2:
                check()
            return False
        with patch.object(export, "frontend_running", side_effect=frontend):
            with self.assertRaises(export.ExportConflict):
                self.exporter.recover(result["backup"])
        self.assertEqual(self.exporter.gamelist.read_bytes(), edited)
        self.assertTrue(self.exporter.pending.exists())

    def test_edit_during_journal_creation_is_not_overwritten(self):
        atomic = export._atomic
        edited = b"<gameList><!--frontend save--></gameList>"
        def save(path, data):
            atomic(path, data)
            if path == self.exporter.pending:
                self.exporter.gamelist.write_bytes(edited)
        with patch.object(export, "_atomic", side_effect=save):
            with self.assertRaises(export.ExportConflict):
                self.apply()
        self.assertEqual(self.exporter.gamelist.read_bytes(), edited)
        self.assertTrue(self.exporter.pending.exists())

    def test_malformed_recovery_record_reports_invalid_transaction(self):
        self.exporter.state.mkdir()
        for value in (None, {}, [None], [123, None]):
            self.exporter.pending.write_text(json.dumps({
                "version": 1, "before": value, "after": [None, None]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Invalid transaction"):
                self.exporter.recover()
            self.assertTrue(self.exporter.pending.exists())

    def test_recovery_and_rollback_do_not_overwrite_later_frontend_edits(self):
        result = self.apply()
        self.edit(lambda node: ET.SubElement(node, "favorite").__setattr__("text", "true"))
        current = self.exporter.gamelist.read_bytes()
        with self.assertRaises(export.ExportConflict):
            self.exporter.recover(result["backup"])
        self.assertEqual(self.exporter.gamelist.read_bytes(), current)
        record = (self.exporter.state / "backups" / f'{result["backup"]}.json').read_bytes()
        self.exporter.pending.write_bytes(record)
        with self.assertRaises(export.ExportConflict):
            self.exporter.recover()
        self.assertEqual(self.exporter.gamelist.read_bytes(), current)
        self.assertTrue(self.exporter.pending.exists())

    def test_partial_media_and_missing_rom_fail_before_gamelist_write(self):
        self.game.media["image"] = png()[:20]
        with self.assertRaises((OSError, ValueError)):
            self.exporter.preview([self.game])
        self.assertFalse(self.exporter.state.exists())
        self.game.media = {}
        self.game.launch_path = self.root / "missing.cue"
        with self.assertRaises(ValueError):
            self.exporter.preview([self.game])
        self.game.launch_path = self.root
        with self.assertRaises(ValueError):
            self.exporter.preview([self.game])

    def test_truncated_jpeg_body_fails_before_writing(self):
        output = BytesIO()
        Image.new("RGB", (8, 8), "blue").save(output, "JPEG")
        self.game.media["image"] = output.getvalue()[:-10]
        with self.assertRaises(OSError):
            self.exporter.preview([self.game])
        self.assertFalse(self.exporter.state.exists())

    def test_stale_media_and_missing_rows_are_not_deleted(self):
        self.apply()
        old_image = self.root / self.node().findtext("image")
        self.game.media = {}
        self.apply()
        self.assertTrue(old_image.exists())
        preview = self.exporter.preview([])
        self.assertFalse(self.exporter.apply([], preview["token"])["changed"])
        self.assertEqual(self.node().findtext("name"), self.game.metadata["name"])

    def test_invalid_xml_and_ledger_version_fail_closed(self):
        self.exporter.gamelist.write_bytes(b"<broken")
        with self.assertRaises(ET.ParseError):
            self.exporter.preview([self.game])
        self.exporter.gamelist.unlink()
        self.exporter.state.mkdir()
        self.exporter.ledger.write_text('{"version": 99}', encoding="utf-8")
        with self.assertRaises(ValueError):
            self.exporter.preview([self.game])

    def test_windows_custom_drive_unc_paths_and_traversal(self):
        self.assertEqual(export.relative_rom_path(
            PureWindowsPath("D:/Custom ROMs/日本/psx"),
            PureWindowsPath("d:/Custom ROMs/日本/psx/Game/Game.m3u")),
            "./Game/Game.m3u")
        self.assertEqual(export.relative_rom_path(
            PureWindowsPath("//server/roms/psx"), PureWindowsPath("//server/roms/psx/Game.cue")),
            "./Game.cue")
        self.assertEqual(export.relative_rom_path(
            PureWindowsPath("D:/Custom ROMs/psx"),
            PureWindowsPath("//?/D:/Custom ROMs/psx/Game.cue")), "./Game.cue")
        self.assertEqual(export.relative_rom_path(
            PureWindowsPath("//?/UNC/server/roms/psx"),
            PureWindowsPath("//server/roms/psx/Game.cue")), "./Game.cue")
        long_name = "/".join(["Long Directory"] * 30) + "/Game.cue"
        self.assertEqual(export.relative_rom_path(
            PureWindowsPath("D:/ROMs"), PureWindowsPath("D:/ROMs/" + long_name)),
            "./" + long_name)
        for outside in ("E:/Custom ROMs/日本/psx/Game.cue",
                        "D:/Custom ROMs/日本/psx/../Other.cue"):
            with self.assertRaises(ValueError):
                export.relative_rom_path(PureWindowsPath("D:/Custom ROMs/日本/psx"),
                                         PureWindowsPath(outside))

    def test_windows_reserved_names_and_ambiguous_drive_relative_paths_fail(self):
        for name in ("CON.cue", "COM1.zip", "LPT1.cue", "CONIN$.cue", "CONOUT$.cue",
                     "COM\u00b9.cue", "Game. ", "Game:stream.cue"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                export.relative_rom_path(PureWindowsPath("D:/ROMs"),
                                         PureWindowsPath("D:/ROMs") / name)
        for path in ("D:Game.cue", "/Game.cue"):
            self.exporter.gamelist.write_text(
                f"<gameList><game><path>{path}</path></game></gameList>", encoding="utf-8")
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.exporter.preview([self.game])

    def test_windows_short_and_long_frontend_paths_do_not_duplicate(self):
        long_root = canonical_fs_path(self.root)
        self.assertEqual(export.relative_rom_path(long_root, self.rom), "./" + self.rom.name)
        if os.name != "nt":
            return
        short_root = _windows_short_path(self.root)
        if short_root is None or Path(short_root) == long_root:
            return
        short_rom = str(Path(short_root) / self.rom.name)
        tree = ET.Element("gameList")
        node = ET.SubElement(tree, "game")
        ET.SubElement(node, "path").text = short_rom
        self.exporter.gamelist.write_bytes(ET.tostring(tree))
        with patch.dict(os.environ, HOME=self.temp.name, USERPROFILE=self.temp.name):
            self.apply()
        self.assertEqual(len(ET.fromstring(self.exporter.gamelist.read_bytes()).findall("game")), 1)
        self.assertEqual(export.relative_rom_path(long_root, short_rom), "./" + self.rom.name)
        self.assertEqual(export.relative_rom_path(short_root, self.rom), "./" + self.rom.name)


def _windows_short_path(path):
    import ctypes
    from ctypes import wintypes
    GetShortPathNameW = ctypes.windll.kernel32.GetShortPathNameW
    GetShortPathNameW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
    GetShortPathNameW.restype = wintypes.DWORD
    text = str(path)
    size = GetShortPathNameW(text, None, 0)
    if not size:
        return None
    buf = ctypes.create_unicode_buffer(size)
    if not GetShortPathNameW(text, buf, size):
        return None
    return buf.value


if __name__ == "__main__":
    unittest.main()
