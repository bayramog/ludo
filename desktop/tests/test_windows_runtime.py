"""Portable build-tool tests. No user settings or native interpreter are imported."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

TOOL = Path(__file__).resolve().parents[1] / "tools" / "prepare-windows-runtime.py"
spec = importlib.util.spec_from_file_location("windows_runtime", TOOL)
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)


class RuntimeTests(unittest.TestCase):
    def test_corrupt_cached_python_is_rejected_without_network_or_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            (cache / Path(runtime.PYTHON_URL).name).write_bytes(b"corrupt")
            with patch.object(runtime.urllib.request, "urlopen") as download:
                with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                    runtime.verified_python(cache)
                download.assert_not_called()

    def test_failed_download_does_not_leave_a_success_shaped_cache(self):
        import io
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            with patch.object(runtime.urllib.request, "urlopen", return_value=io.BytesIO(b"corrupt")):
                with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                    runtime.verified_python(cache)
            self.assertEqual(list(cache.iterdir()), [])

    def test_staging_keeps_backend_helpers_and_built_assets_after_relocation(self):
        with tempfile.TemporaryDirectory(prefix="ludo-東京-") as tmp:
            base = Path(tmp)
            desktop = base / "source"
            (desktop / "backend").mkdir(parents=True)
            (desktop / "dist" / "assets").mkdir(parents=True)
            for name in ("server.py", "windows_lifetime.py"):
                (desktop / "backend" / name).write_text(name)
            (desktop / "package.json").write_text(json.dumps({"version": "1.2.3"}))
            (desktop / "dist" / "index.html").write_text("built UI")
            (desktop / "dist" / "assets" / "app.js").write_text("bundled JS")
            target = base / "packaged"
            with patch.object(runtime, "DESKTOP", desktop):
                runtime.stage_sources(target)
            moved = base / "relocated"
            target.rename(moved)
            source = moved / "app-src" / "desktop"
            self.assertEqual((source / "backend" / "windows_lifetime.py").read_text(), "windows_lifetime.py")
            self.assertEqual((source / "dist" / "assets" / "app.js").read_text(), "bundled JS")
            self.assertEqual(json.loads((source / "package.json").read_text())["version"], "1.2.3")

    def test_provenance_copies_license_variants_and_hashes_staged_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            (target / "python").mkdir()
            (target / "python" / "LICENSE.txt").write_text("Python license fixture")
            info = target / "python" / "Lib" / "site-packages" / "fixture-1.2.dist-info"
            info.mkdir(parents=True)
            (info / "METADATA").write_text("Name: fixture\nVersion: 1.2\n")
            (info / "LICENSE.rst").write_text("Fixture redistribution notice")
            (info / "RECORD").write_text("fixture-1.2.dist-info/LICENSE.rst,,\n")
            runtime.write_notices(target, "1.2.3", "fixture-commit")
            notices = target / "notices"
            payload = json.loads((notices / "provenance.json").read_text())
            self.assertEqual(payload["packages"][0]["licenses"],
                             ["python-packages/fixture/fixture-1.2.dist-info/LICENSE.rst"])
            self.assertEqual((notices / payload["packages"][0]["licenses"][0]).read_text(),
                             "Fixture redistribution notice")
            self.assertEqual(payload["files"]["python/LICENSE.txt"],
                             runtime.sha256(target / "python" / "LICENSE.txt"))
            self.assertEqual(payload["version"], "1.2.3")
            self.assertEqual(payload["commit"], "fixture-commit")

    def test_missing_redistribution_notice_fails_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            (target / "python").mkdir()
            (target / "python" / "LICENSE.txt").write_text("Python license fixture")
            info = target / "python" / "Lib" / "site-packages" / "fixture-1.2.dist-info"
            info.mkdir(parents=True)
            (info / "METADATA").write_text("Name: fixture\nVersion: 1.2\n")
            (info / "RECORD").write_text("")
            with self.assertRaisesRegex(RuntimeError, "No redistribution license"):
                runtime.write_notices(target, "1.2.3", "fixture-commit")


if __name__ == "__main__":
    unittest.main()
