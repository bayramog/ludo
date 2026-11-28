"""Regenerate the reviewed RetroBat inventory without changing issue receipts."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from acceptance import write_generated_file

ROOT = Path(__file__).resolve().parents[2]
SOURCE_URL = "https://github.com/RetroBat-Official/retrobat/blob/8.3.1/system/templates/emulationstation/es_systems.cfg"
SOURCE_SHA = "ab9ddf3a05cc93d3d1b54f0d47e4e9796c0e3bb226857c45501f0422e5bc476a"


def generate(raw):
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError("Source differs from the reviewed RetroBat 8.3.1 manifest; review scope before regenerating.")
    systems = []
    seen = collections.Counter()
    excluded_names = {"amazon", "steam", "gog", "epic", "eagames", "Windows", "recomp", "flash"}
    fantasy_names = {"pico8", "tic80", "wasm4", "lowresnx", "vircon32"}
    for system in ET.fromstring(raw):
        name = system.findtext("name")
        seen[name] += 1
        key = name if seen[name] == 1 else f"{name}#{seen[name]}"
        hardware = system.findtext("hardware")
        if name in fantasy_names:
            scope = "excluded"
            reason = "Fantasy-console runtime: user excluded these on 2026-11-15 to focus on existing hardware emulation."
        elif name in excluded_names or hardware in ("port", "pinball", "system", None, "MESS"):
            scope = "excluded"
            reason = ("Storefront/native Windows games, recompilation or web runtime." if name in excluded_names else
                      "Source port/native game or engine." if hardware == "port" else
                      "Pinball simulator/native game; outside console/handheld/arcade/computer emulation scope." if hardware == "pinball" else
                      "Utility or placeholder, not a launchable emulated system.")
        else:
            scope = "included"
            reason = "Console, handheld, arcade, computer or hardware expansion emulation."
        backends = []
        for emulator_node in system.findall("./emulators/emulator"):
            emulator = emulator_node.get("name")
            cores = [core.text.strip() for core in emulator_node.findall(".//core")
                     if core.text and core.text.strip()]
            ids = [f"CORE-{core}" for core in cores] if emulator == "libretro" else [f"EMU-{emulator}"]
            backends.append(dict(emulator=emulator, cores=cores,
                                 tracking_ids=ids if scope == "included" else [],
                                 save="unknown", savestate="unknown", evidence=[]))
        systems.append(dict(id=key, system=name, name=system.findtext("fullname"), hardware=hardware,
                            scope=scope, scope_reason=reason, frontend_platform=system.findtext("platform"),
                            romm_platform=None, romm_mapping_status="unverified", path=system.findtext("path"),
                            extensions=(system.findtext("extension") or "").split(),
                            command=system.findtext("command"), backends=backends))
    return dict(schema_version=1, generated_on="2026-11-15",
                source=dict(url=SOURCE_URL, tag="8.3.1", sha256=SOURCE_SHA),
                policy=dict(target="Windows 11 x64", artifacts=["per-user NSIS installer", "portable ZIP"],
                            direction="RomM to frontend; preserve user edits", lifetime="decision pending F0-03",
                            status="inventory only; no Windows runtime support claimed"), systems=systems)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Reviewed RetroBat 8.3.1 es_systems.cfg")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/windows/support-matrix.json")
    args = parser.parse_args()
    try:
        matrix = generate(args.source.read_bytes())
        write_generated_file(args.output, json.dumps(matrix, indent=2, ensure_ascii=False) + "\n")
    except (OSError, ValueError) as error:
        parser.exit(2, f"Inventory generation failed: {error}\n")
    print(json.dumps(dict(scope=dict(collections.Counter(row["scope"] for row in matrix["systems"])))))


if __name__ == "__main__":
    main()
