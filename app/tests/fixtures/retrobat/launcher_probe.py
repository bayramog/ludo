"""Portable child-process probe; never starts an emulator."""
import json
import os
from pathlib import Path
import sys
import time

Path(os.environ["LUDO_RETROBAT_PROBE"]).write_text(
    json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd()}, ensure_ascii=False),
    encoding="utf-8")
print("x" * 200000, flush=True)
print("fixture diagnostic", flush=True)
time.sleep(float(os.environ.get("LUDO_RETROBAT_PROBE_DELAY", "0")))
sys.exit(int(os.environ.get("LUDO_RETROBAT_PROBE_EXIT", "0")))
