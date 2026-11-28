"""Offline release checks shared by CI and release rehearsals."""
import argparse
import hashlib
import json
import re
import struct
import zipfile
from pathlib import Path


SUFFIXES = (
    "-decky.zip",
    "-x86_64.AppImage",
    "-aarch64.AppImage",
    "-windows-x64-setup.exe",
    "-windows-x64.zip",
)


def version_from_tag(root, tag):
    if not re.fullmatch(r"v\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?", tag):
        raise ValueError(f"invalid release tag: {tag!r}")
    version = tag[1:]
    for package in ("desktop/package.json", "decky_plugin/package.json"):
        if json.loads((root / package).read_text(encoding="utf-8"))["version"] != version:
            raise ValueError(f"{package} disagrees with {tag}")
    return version


def verify_assets(directory, version, commit):
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("a full source commit SHA is required")
    expected = {f"Ludo-v{version}{suffix}" for suffix in SUFFIXES}
    actual = {p.name for p in directory.iterdir() if p.name.startswith("Ludo-v")}
    if actual != expected:
        raise ValueError(f"asset set mismatch: missing={sorted(expected - actual)}, "
                         f"unexpected={sorted(actual - expected)}")
    assets = []
    for name in sorted(expected):
        path = directory / name
        if not path.is_file() or path.stat().st_size <= 1_000_000:
            raise ValueError(f"missing or undersized asset: {name}")
        with path.open("rb") as stream:
            header = stream.read(64)
        if name.endswith(".zip"):
            with zipfile.ZipFile(path) as archive:
                if not archive.namelist() or archive.testzip() is not None:
                    raise ValueError(f"empty or corrupt ZIP: {name}")
                if name.endswith("-decky.zip"):
                    packages = [n for n in archive.namelist() if n.count("/") == 1
                                and n.endswith("/package.json")]
                    if len(packages) != 1 or json.loads(archive.read(packages[0]))["version"] != version:
                        raise ValueError(f"Decky embedded version mismatch: {name}")
        elif name.endswith(".AppImage"):
            machine = 62 if name.endswith("-x86_64.AppImage") else 183
            if (header[:6] != b"\x7fELF\x02\x01"
                    or header[8:11] != b"AI\x02"
                    or struct.unpack("<H", header[18:20])[0] != machine):
                raise ValueError(f"invalid AppImage architecture/header: {name}")
        else:
            with path.open("rb") as stream:
                if header[:2] != b"MZ":
                    raise ValueError(f"invalid installer: {name}")
                stream.seek(struct.unpack("<I", header[60:64])[0])
                if stream.read(4) != b"PE\0\0":
                    raise ValueError(f"invalid installer PE header: {name}")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        assets.append({"name": name, "size": path.stat().st_size, "sha256": digest})
    return {"version": version, "commit": commit, "assets": assets}


def verify_published(release, manifest, *, draft=False):
    tag = f'v{manifest["version"]}'
    if release["tag_name"] != tag or release["draft"] != draft:
        raise ValueError(f"release is not {'staged' if draft else 'published'} at {tag}")
    if release["prerelease"] != ("-" in manifest["version"]):
        raise ValueError("release channel disagrees with version")
    expected = {a["name"]: a["size"] for a in manifest["assets"]}
    expected["release-manifest.json"] = None
    expected["SHA256SUMS"] = None
    actual = {a["name"]: a["size"] for a in release["assets"]}
    if actual.keys() != expected.keys() or any(
        size is not None and actual[name] != size for name, size in expected.items()
    ):
        raise ValueError("published assets disagree with verified manifest")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--tag", required=True)
    parser.add_argument("--assets", type=Path)
    parser.add_argument("--commit")
    parser.add_argument("--published", type=Path)
    parser.add_argument("--draft", action="store_true")
    args = parser.parse_args()
    version = version_from_tag(args.root, args.tag)
    if args.assets:
        manifest = verify_assets(args.assets, version, args.commit or "")
        if args.published:
            verify_published(json.loads(args.published.read_text(encoding="utf-8")), manifest,
                             draft=args.draft)
        else:
            (args.assets / "release-manifest.json").write_text(
                json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            (args.assets / "SHA256SUMS").write_text(
                "".join(f'{a["sha256"]}  {a["name"]}\n' for a in manifest["assets"]),
                encoding="utf-8")
    print(f"release contract OK: {args.tag}")


if __name__ == "__main__":
    main()
