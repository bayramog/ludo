"""Regenerate the reviewed RetroBat inventory without changing issue receipts."""
import argparse
import collections
import hashlib
import importlib.util
import json
from pathlib import Path

from acceptance import write_generated_file

ROOT = Path(__file__).resolve().parents[2]
SOURCE_URL = "https://github.com/RetroBat-Official/retrobat/blob/8.3.1/system/templates/emulationstation/es_systems.cfg"
SOURCE_SHA = "ab9ddf3a05cc93d3d1b54f0d47e4e9796c0e3bb226857c45501f0422e5bc476a"


def generate(raw):
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError("Source differs from the reviewed RetroBat 8.3.1 manifest; review scope before regenerating.")
    spec = importlib.util.spec_from_file_location(
        "support_matrix", Path(__file__).with_name("generate-support-matrix.py"))
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    return generator.generate()["support-matrix.json"]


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
