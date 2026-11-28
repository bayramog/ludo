"""Job setup must contain descendants, or fail startup rather than run unowned."""
import importlib.util
from pathlib import Path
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
        assert limits.BasicLimitInformation.LimitFlags == 0x2000
    if failure in ("limits", "assign"):
        kernel.CloseHandle.assert_called_once_with(123)
    else:
        kernel.CloseHandle.assert_not_called()
    if failure in ("create", "limits"):
        kernel.AssignProcessToJobObject.assert_not_called()
