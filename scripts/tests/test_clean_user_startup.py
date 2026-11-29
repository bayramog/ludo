"""Real desktop transport/backend startup with an empty, disposable user profile."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
CHILD = r"""
import json
from pathlib import Path
import runpy
import sys
import threading

root, ready = map(Path, sys.argv[1:])
server = runpy.run_path(str(root / "desktop/backend/server.py"))
httpd, engine = server["serve"]("127.0.0.1", 0)
thread = threading.Thread(target=httpd.serve_forever)
thread.start()
try:
    pending = ready.with_suffix(".tmp")
    pending.write_text(json.dumps({"port": httpd.server_port}), encoding="utf-8")
    pending.replace(ready)
    sys.stdin.readline()
finally:
    httpd.shutdown()
    thread.join(timeout=5)
    httpd.server_close()
    engine.stop()
"""


class CleanUserStartupTests(unittest.TestCase):
    def test_empty_profile_serves_unconfigured_rpc_and_stops(self):
        scratch = ROOT / "compat-evidence"
        scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="startup spaces \u00f6\u011f %50-", dir=scratch) as temp:
            home = Path(temp)
            env = {key: value for key, value in os.environ.items()
                   if key.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT"}}
            env.update(
                HOME=str(home), USERPROFILE=str(home), USER="ludo-baseline",
                USERNAME="ludo-baseline", LOCALAPPDATA=str(home / "AppData/Local"),
                APPDATA=str(home / "AppData/Roaming"),
                XDG_CONFIG_HOME=str(home / ".config"),
                XDG_DATA_HOME=str(home / ".local/share"),
                XDG_CACHE_HOME=str(home / ".cache"),
                PYTHONPATH=os.pathsep.join((str(ROOT / "engine"), str(ROOT / "app"))),
                PYTHONIOENCODING="utf-8",
                TMPDIR=str(home), TMP=str(home), TEMP=str(home),
            )
            ready = home / "ready.json"
            with (home / "startup.log").open("w", encoding="utf-8") as log:
                child = subprocess.Popen(
                    [sys.executable, "-u", "-c", CHILD, str(ROOT), str(ready)],
                    cwd=ROOT, env=env, stdin=subprocess.PIPE,
                    stdout=log, stderr=subprocess.STDOUT, text=True,
                )
                try:
                    deadline = time.monotonic() + 30
                    while not ready.exists() and child.poll() is None and time.monotonic() < deadline:
                        time.sleep(.05)
                    self.assertTrue(ready.exists(), "Clean-user backend did not become ready")
                    self.assertIsNone(child.poll(), "Clean-user backend exited after becoming ready")
                    port = json.loads(ready.read_text(encoding="utf-8"))["port"]
                    request = Request(
                        f"http://127.0.0.1:{port}/api/get_config",
                        data=b'{"args":[]}', headers={"Content-Type": "application/json"},
                    )
                    with urlopen(request, timeout=10) as response:
                        payload = json.load(response)
                    self.assertNotIn("error", payload)
                    self.assertFalse(payload["result"]["configured"])
                    self.assertNotIn("error", payload["result"])
                    child.communicate("\n", timeout=15)
                    self.assertEqual(child.returncode, 0)
                    self.assertTrue(any(home.rglob("settings.ini")), "Startup did not create settings")
                    with self.assertRaises(OSError):
                        urlopen(request, timeout=1)
                finally:
                    if child.poll() is None:
                        child.kill()
                        child.wait(timeout=10)
                    if child.stdin is not None:
                        child.stdin.close()
                    log = (home / "startup.log").read_text(encoding="utf-8")
                    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
                    sys.stdout.write(log.encode(encoding, errors="replace").decode(encoding, errors="replace"))


if __name__ == "__main__":
    unittest.main()
