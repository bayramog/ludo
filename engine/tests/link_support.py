"""Create real filesystem links for refusal tests, probing the OS capability.

Unprivileged Windows (no Developer Mode / SeCreateSymbolicLinkPrivilege)
refuses symlink creation with WinError 1314. Directory links then fall back to
an NTFS junction, which is also a reparse point and exercises the same
save_adapters._is_link refusal. File symlinks have no unprivileged
equivalent, so only that case skips, and only when creation actually failed:
Windows CI with Developer Mode still runs every symlink assertion.
"""
import os
from pathlib import Path
import sys

_SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts'
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))
from test_support import LINK_PROBE_SKIP_MARKER

SYMLINK_PRIVILEGE_NOT_HELD = 1314


def windows_host():
    """Isolated so tests can simulate WinError 1314 without patching os.name.

    pathlib.Path uses the process-wide os.name; patching that on Linux/macOS
    makes Path() try to construct WindowsPath and raise NotImplementedError.
    """
    return os.name == 'nt'


def make_link(test, link, target, *, directory=False):
    """Create ``link`` -> ``target``; return 'symlink' or 'junction'."""
    link, target = Path(link), Path(target)
    try:
        link.symlink_to(target, target_is_directory=directory)
        return 'symlink'
    except OSError as error:
        if not windows_host() or getattr(error, 'winerror', None) != SYMLINK_PRIVILEGE_NOT_HELD:
            raise
    if directory:
        import _winapi
        _winapi.CreateJunction(str(target.absolute()), str(link))
        return 'junction'
    # Reason is exactly the marker. The runner accepts only this skip, and
    # only when this exact one-line record is also printed (after WinError 1314).
    # Leading newline so unittest progress dots cannot prefix the record.
    print(f'\n{LINK_PROBE_SKIP_MARKER} {test.id()}', flush=True)
    test.skipTest(LINK_PROBE_SKIP_MARKER)
