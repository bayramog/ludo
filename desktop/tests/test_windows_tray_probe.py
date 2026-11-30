"""Portable process-tree regressions for the Windows-native tray fixture."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "windows_tray_probe", Path(__file__).with_name("windows_tray_probe.py"))
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class ProcessTreeTests(unittest.TestCase):
    def process(self, pid, ppid, script):
        return SimpleNamespace(pid=pid, ppid=lambda: ppid, create_time=lambda: float(pid),
                               cmdline=lambda: ["python.exe", script])

    def test_redirectors_count_once_but_all_fixture_processes_are_tracked(self):
        root = self.process(1, 99, "electron.exe")
        children = [self.process(2, 1, "server.py"), self.process(3, 2, "server.py"),
                    self.process(4, 3, "middle"), self.process(5, 4, "middle"),
                    self.process(6, 5, "leaf"), self.process(7, 6, "leaf")]
        root.children = lambda recursive: children
        with patch.object(probe.psutil, "Process", return_value=root):
            tree = probe.process_tree(1)
        self.assertEqual([p["pid"] for p in tree], list(range(1, 8)))
        self.assertEqual([p["pid"] for p in tree if p["backendRoot"]], [2])

    def test_embedded_interpreters_do_not_hide_a_rival_backend(self):
        root = self.process(1, 99, "electron.exe")
        root.children = lambda recursive: [self.process(2, 1, "server.py"),
                                           self.process(3, 1, "server.py")]
        with patch.object(probe.psutil, "Process", return_value=root):
            tree = probe.process_tree(1)
        self.assertEqual([p["pid"] for p in tree if p["backendRoot"]], [2, 3])

    def test_exited_root_has_no_remaining_tree(self):
        with patch.object(probe.psutil, "Process", side_effect=probe.psutil.NoSuchProcess(1)):
            self.assertEqual(probe.process_tree(1), [])
