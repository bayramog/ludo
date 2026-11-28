"""The hash inventory is an exact CPython 3.11 payload, not a version-only smoke."""

from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verify_windows_native as verifier


class NativeVerifierTests(unittest.TestCase):
    def test_wrong_interpreter_fails_before_loading_or_inspecting_payload(self):
        for implementation, version in (('cpython', (3, 13)), ('pypy', (3, 11))):
            with self.subTest(implementation=implementation, version=version), \
                    patch.object(verifier, 'sys', types.SimpleNamespace(
                        platform='win32', version_info=version,
                        implementation=types.SimpleNamespace(name=implementation),
                        version=f'{version[0]}.{version[1]}.9')), \
                    patch.object(verifier.platform, 'machine', return_value='AMD64'), \
                    patch.object(verifier.importlib.metadata, 'distribution') as distribution, \
                    patch.object(verifier, 'inspect_pe') as inspect:
                with self.assertRaisesRegex(SystemExit, 'requires Windows x64 CPython 3.11'):
                    verifier.main()
                distribution.assert_not_called()
                inspect.assert_not_called()


if __name__ == '__main__':
    unittest.main()
