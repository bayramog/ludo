"""Release provenance and installer validation, independent of the transport."""
import hashlib
import json
import re
import shutil
import tempfile
from contextlib import ExitStack, contextmanager
from pathlib import Path
from urllib.parse import quote, urlsplit

from romm_sync_engine.process_lock import ProcessLock


def is_release_version(value) -> bool:
    if not isinstance(value, str) or not re.fullmatch(
            r"v?(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
            r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
            r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?", value):
        return False
    pre = value.split("+", 1)[0].partition("-")[2]
    return all(not (part.isdigit() and len(part) > 1 and part.startswith("0"))
               for part in pre.split("."))


def validate_asset(release: dict, asset: dict, repository: str, api: str) -> None:
    tag, name = release.get("tag_name", ""), asset.get("name", "")
    if not is_release_version(tag):
        raise ValueError("Invalid release version")
    if (not name or name in {".", ".."} or name.endswith((" ", "."))
            or any(c in '<>:"/\\|?*' or ord(c) < 32 for c in name)
            or re.match(r"(?i)^(?:CON|PRN|AUX|NUL|COM[1-9\u00b9\u00b2\u00b3]|LPT[1-9\u00b9\u00b2\u00b3])(?:\.|$)", name)):
        raise ValueError("Invalid update asset name")
    public = f"https://github.com/{repository}/releases/download/{quote(tag, safe='')}/{quote(name, safe='')}"
    if asset.get("browser_download_url") != public:
        raise ValueError("Release artifact does not belong to this repository")
    api_url = asset.get("url")
    if api_url and not re.fullmatch(re.escape(api) + r"/releases/assets/\d+", api_url):
        raise ValueError("Release asset API does not belong to this repository")
    # Reject credentials, query strings and fragments rather than normalizing
    # attacker-controlled URLs into apparently trusted ones.
    for url in (public, api_url):
        if url:
            parsed = urlsplit(url)
            if parsed.username or parsed.password or parsed.query or parsed.fragment:
                raise ValueError("Invalid release artifact URL")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_windows_installer(path: Path) -> None:
    """Require a PE installer, allowing NSIS's x86 bootstrap for x64 payloads.

    The release's exact x64 asset name and SHA-256 bind the payload architecture;
    PE checks reject corrupt files and ARM executables, not NSIS's stub.
    """
    with path.open("rb") as stream:
        header = stream.read(64)
        if len(header) != 64 or header[:2] != b"MZ":
            raise ValueError("Downloaded file is not a Windows installer")
        offset = int.from_bytes(header[60:64], "little")
        if offset < 64 or offset > path.stat().st_size - 26:
            raise ValueError("Invalid Windows PE header")
        stream.seek(offset)
        pe = stream.read(26)
        machine, magic = int.from_bytes(pe[4:6], "little"), int.from_bytes(pe[24:26], "little")
        if pe[:4] != b"PE\0\0" or (machine, magic) not in {(0x8664, 0x20B), (0x14C, 0x10B)}:
            raise ValueError("Invalid Windows x64 installer bootstrap")


@contextmanager
def locked_state(state: Path):
    """Reject still-draining or foreign sync/install writers before snapshotting."""
    profiles = state / "profiles"
    roots = [state]
    if profiles.exists():
        roots.extend(sorted(path for path in profiles.iterdir() if path.is_dir()))
    with ExitStack() as locks:
        for root in roots:
            for name in ("autosync.lock", "installs.lock"):
                lock = ProcessLock(root / name)
                if not lock.acquire():
                    raise RuntimeError(f"Sync or installs are still active in {root}; close other Ludo instances")
                locks.callback(lock.release)
        yield


def backup_state(state: Path, destination: Path, provenance: dict) -> Path:
    """Snapshot all profiles before handoff; never publish a partial backup.

    Updates live under the machine state root and are excluded to avoid
    recursively copying downloads/backups. External ROMs/saves are untouched.
    """
    state, destination = state.resolve(), destination.resolve()
    updates = state / "updates"
    if destination.is_relative_to(state) and not destination.is_relative_to(updates):
        raise ValueError("Backup destination must be outside state or under updates")
    destination.mkdir(parents=True, exist_ok=True, mode=0o700)
    def exclude(directory, names):
        return [name for name in names
                if Path(directory) / name == updates
                or ((Path(directory) == state or Path(directory).parent == state / "profiles")
                    and name in {"autosync.lock", "installs.lock"})
                or (Path(directory) / name).is_socket()]
    with tempfile.TemporaryDirectory(dir=destination, prefix=".backup-") as temp:
        staged = Path(temp) / "snapshot"
        staged.mkdir(mode=0o700)
        shutil.copytree(state, staged / "state",
                        ignore=exclude,
                        symlinks=True)
        (staged / "provenance.json").write_text(
            json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
        final = destination / Path(temp).name.removeprefix(".")
        staged.rename(final)
    return final
