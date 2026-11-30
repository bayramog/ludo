"""Job setup must contain descendants, or fail startup rather than run unowned."""
import importlib.util
import errno
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.mark.parametrize("failure", [None, "create", "limits", "assign"])
def test_windows_job_setup_and_failure_cleanup(monkeypatch, failure):
    spec = importlib.util.spec_from_file_location(
        "ludo_windows_job_test", Path(__file__).resolve().parents[2] /
        "desktop/backend/windows_lifetime.py")
    lifetime = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lifetime)
    kernel = SimpleNamespace(
        CreateJobObjectW=Mock(return_value=0 if failure == "create" else 123),
        SetInformationJobObject=Mock(return_value=failure != "limits"),
        AssignProcessToJobObject=Mock(return_value=failure != "assign"),
        GetCurrentProcess=Mock(return_value=456),
        CloseHandle=Mock())
    monkeypatch.setattr(lifetime.ctypes, "WinDLL", Mock(return_value=kernel), raising=False)
    monkeypatch.setattr(lifetime.ctypes, "get_last_error", lambda: 5, raising=False)
    monkeypatch.setattr(lifetime.ctypes, "WinError",
                        lambda code: OSError(code, "fixture job failure"), raising=False)
    if failure:
        with pytest.raises(OSError, match="fixture job failure"):
            lifetime.own_process_tree()
    else:
        lifetime.own_process_tree()
        kernel.AssignProcessToJobObject.assert_called_once_with(123, 456)
        limits = kernel.SetInformationJobObject.call_args.args[2]._obj
        assert limits.BasicLimitInformation.LimitFlags == 0x2000 | 0x800
    if failure in ("limits", "assign"):
        kernel.CloseHandle.assert_called_once_with(123)
    else:
        kernel.CloseHandle.assert_not_called()
    if failure in ("create", "limits"):
        kernel.AssignProcessToJobObject.assert_not_called()


def test_owner_pipe_setup_failure_releases_its_private_descriptor(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "ludo_windows_owner_test", Path(__file__).resolve().parents[2] /
        "desktop/backend/windows_lifetime.py")
    lifetime = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lifetime)
    owner_fd, writer_fd = os.pipe()
    kernel = SimpleNamespace(SetStdHandle=Mock(return_value=0))
    monkeypatch.setattr(lifetime, "own_process_tree", lambda: None)
    monkeypatch.setattr(lifetime, "os", SimpleNamespace(
        dup=lambda _fd: owner_fd, dup2=lambda _source, _target: None,
        devnull=os.devnull, close=os.close))
    monkeypatch.setitem(sys.modules, "msvcrt", SimpleNamespace(get_osfhandle=lambda _fd: 123))
    monkeypatch.setattr(lifetime.ctypes, "WinDLL", Mock(return_value=kernel), raising=False)
    monkeypatch.setattr(lifetime.ctypes, "get_last_error", lambda: 5, raising=False)
    monkeypatch.setattr(lifetime.ctypes, "WinError",
                        lambda code: OSError(code, "fixture stdin failure"), raising=False)
    try:
        with pytest.raises(OSError, match="fixture stdin failure"):
            lifetime.watch_owner()
        with pytest.raises(OSError) as error:
            os.fstat(owner_fd)
        assert error.value.errno == errno.EBADF
    finally:
        os.close(writer_fd)
        try:
            os.close(owner_fd)
        except OSError as error:
            if error.errno != errno.EBADF:
                raise
