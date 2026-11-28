"""Offline release checks shared by CI and release rehearsals."""
import argparse
import hashlib
import json
import re
import stat
import struct
import zipfile
from pathlib import Path, PureWindowsPath


SUFFIXES = (
    "-decky.zip",
    "-x86_64.AppImage",
    "-aarch64.AppImage",
    "-win-x64-setup.exe",
    "-win-x64-portable.zip",
)

VERSION_PATTERN = (
    r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
    r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
)


def version_from_tag(root, tag):
    if not re.fullmatch("v" + VERSION_PATTERN, tag):
        raise ValueError(f"invalid release tag: {tag!r}")
    version = tag[1:]
    for package in ("desktop/package.json", "decky_plugin/package.json"):
        if json.loads((root / package).read_text(encoding="utf-8"))["version"] != version:
            raise ValueError(f"{package} disagrees with {tag}")
    return version


def verify_pe(stream, name, *, x64=False):
    header = stream.read(64)
    if len(header) != 64 or header[:2] != b"MZ":
        raise ValueError(f"invalid PE executable: {name}")
    offset = struct.unpack("<I", header[60:64])[0]
    if offset < 64:
        raise ValueError(f"invalid PE offset: {name}")
    stream.seek(offset)
    pe = stream.read(6)
    if len(pe) != 6 or pe[:4] != b"PE\0\0":
        raise ValueError(f"invalid PE header: {name}")
    machine = struct.unpack("<H", pe[4:])[0]
    if machine not in ((0x8664,) if x64 else (0x14c, 0x8664)):
        raise ValueError(f"invalid PE architecture: {name}")


def verify_portable(archive, name):
    paths = {}
    for entry in archive.infolist():
        path = entry.orig_filename
        parts = path.rstrip("/").split("/")
        if (not path or "\\" in path or PureWindowsPath(path).drive
                or any(not p or p in (".", "..") or p.endswith((".", " "))
                       or re.search(r'[<>:"|?*\x00-\x1f]', p)
                       or re.fullmatch(
                           r"CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[1-9\u00b9\u00b2\u00b3]",
                           p.split(".")[0].rstrip(" "), re.IGNORECASE) for p in parts)
                or stat.S_ISLNK(entry.external_attr >> 16)):
            raise ValueError(f"unsafe Windows ZIP path: {path!r}")
        key = path.rstrip("/").casefold()
        if key in paths:
            raise ValueError(f"duplicate Windows ZIP path: {path!r}")
        paths[key] = entry
    for key in paths:
        parents = key.split("/")[:-1]
        for i in range(1, len(parents) + 1):
            parent = paths.get("/".join(parents[:i]))
            if parent is not None and not parent.is_dir():
                raise ValueError(f"Windows ZIP file/directory conflict: {key}")
    executables = [entry for key, entry in paths.items()
                   if key.split("/")[-1] == "ludo.exe" and not entry.is_dir()]
    if len(executables) != 1:
        raise ValueError(f"portable ZIP must contain exactly one Ludo.exe: {name}")
    exe = executables[0]
    base = exe.filename.rpartition("/")[0]
    package = paths.get(f"{base + '/' if base else ''}resources/app.asar".casefold())
    if package is None or package.is_dir() or not package.file_size:
        raise ValueError(f"portable ZIP missing resources/app.asar beside Ludo.exe: {name}")
    with archive.open(exe) as stream:
        verify_pe(stream, exe.filename, x64=True)


def verify_assets(directory, version, commit):
    if not re.fullmatch(VERSION_PATTERN, version):
        raise ValueError("invalid release version")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("a full source commit SHA is required")
    expected = {f"Ludo-v{version}{suffix}" for suffix in SUFFIXES}
    actual = {p.name for p in directory.iterdir()
              if p.name not in ("release-manifest.json", "SHA256SUMS")}
    if actual != expected:
        raise ValueError(f"asset set mismatch: missing={sorted(expected - actual)}, "
                         f"unexpected={sorted(actual - expected)}")
    assets = []
    for name in sorted(expected):
        path = directory / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size <= 1_000_000:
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
                else:
                    verify_portable(archive, name)
        elif name.endswith(".AppImage"):
            machine = 62 if name.endswith("-x86_64.AppImage") else 183
            if (header[:6] != b"\x7fELF\x02\x01"
                    or header[8:11] != b"AI\x02"
                    or struct.unpack("<H", header[18:20])[0] != machine):
                raise ValueError(f"invalid AppImage architecture/header: {name}")
        else:
            with path.open("rb") as stream:
                verify_pe(stream, name)
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        assets.append({"name": name, "size": path.stat().st_size, "sha256": digest})
    return {"version": version, "commit": commit, "assets": assets}


def verify_published(release, manifest, *, draft=False):
    version = manifest["version"]
    if (not re.fullmatch(VERSION_PATTERN, version)
            or not re.fullmatch(r"[0-9a-f]{40}", manifest["commit"])):
        raise ValueError("invalid manifest identity")
    names = {f"Ludo-v{version}{suffix}" for suffix in SUFFIXES}
    entries = manifest["assets"]
    if (len(entries) != len(names) or {a["name"] for a in entries} != names
            or any(type(a["size"]) is not int or a["size"] <= 1_000_000
                   or not re.fullmatch(r"[0-9a-f]{64}", a["sha256"]) for a in entries)):
        raise ValueError("invalid manifest asset set or checksum")
    tag = f'v{manifest["version"]}'
    if release["tag_name"] != tag or release["draft"] != draft:
        raise ValueError(f"release is not {'staged' if draft else 'published'} at {tag}")
    if release["prerelease"] != ("-" in manifest["version"]):
        raise ValueError("release channel disagrees with version")
    expected = {a["name"]: a["size"] for a in manifest["assets"]}
    expected["release-manifest.json"] = None
    expected["SHA256SUMS"] = None
    actual = {a["name"]: a["size"] for a in release["assets"]}
    if len(release["assets"]) != len(expected) or actual.keys() != expected.keys() or any(
        size is not None and actual[name] != size for name, size in expected.items()
    ):
        raise ValueError("published assets disagree with verified manifest")


def verify_downloads(release, manifest):
    import requests

    verify_published(release, manifest)
    names = {a["name"] for a in manifest["assets"]}
    urls = {a["name"]: a["browser_download_url"] for a in release["assets"]
            if a["name"] in names}
    for asset in manifest["assets"]:
        digest = hashlib.sha256()
        size = 0
        with requests.get(urls[asset["name"]], stream=True, timeout=30) as response:
            response.raise_for_status()
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                size += len(chunk)
                digest.update(chunk)
        if size != asset["size"] or digest.hexdigest() != asset["sha256"]:
            raise ValueError(f"anonymous download disagrees with manifest: {asset['name']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--tag", required=True)
    parser.add_argument("--assets", type=Path)
    parser.add_argument("--commit")
    parser.add_argument("--published", type=Path)
    parser.add_argument("--draft", action="store_true")
    args = parser.parse_args()
    if (args.published or args.commit or args.draft) and not args.assets:
        parser.error("--published, --commit and --draft require --assets")
    if args.draft and not args.published:
        parser.error("--draft requires --published")
    version = version_from_tag(args.root, args.tag)
    if args.assets:
        manifest = verify_assets(args.assets, version, args.commit or "")
        if args.published:
            verify_published(json.loads(args.published.read_text(encoding="utf-8")), manifest,
                             draft=args.draft)
        else:
            (args.assets / "release-manifest.json").write_text(
                json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
            (args.assets / "SHA256SUMS").write_text(
                "".join(f'{a["sha256"]}  {a["name"]}\n' for a in manifest["assets"]),
                encoding="utf-8", newline="\n")
    print(f"release contract OK: {args.tag}")


if __name__ == "__main__":
    main()
