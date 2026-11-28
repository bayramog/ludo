"""Facts about the shell Ludo is running inside.

The backend is one piece of code with two hosts: the Decky plugin on a Steam
Deck and the desktop shell on a PC. They agree on everything except a handful
of deployment facts — what version this build is, which release asset its
updater should pull, and where it may write downloads.

Those used to live as module globals in the Decky plugin's ``main.py``, which
made the plugin the definition of the app: the desktop backend had to import
that module and reassign ``PLUGIN_VERSION`` and call ``set_asset_suffix()`` to
correct facts about itself. A host passes them in instead, so neither shell has
to reach into the other's globals, and a test can construct one outright.
"""
from dataclasses import dataclass
from pathlib import Path
import re

RELEASE_REPOSITORY = "bayramog/ludo"
UPDATE_SUFFIXES = {
    "decky": "-decky.zip",
    "windows-installer": "-windows-x64-setup.exe",
    "manual": "-windows-x64-portable.zip",
}


@dataclass(frozen=True)
class HostProfile:
    """Deployment facts the backend can't derive on its own.

    version:       semver of the running build, without a leading 'v'. Drives
                   the update check's "current" and the RomM client version.
    asset_suffix:  suffix of the GitHub release asset this shell updates from.
                   Both shells share one release and differ only in which asset
                   they want ('-decky.zip' vs '-x86_64.AppImage').
    download_dir:  writable directory for downloaded update artifacts.
    name:          human-readable host, for logs.
    retrobat_root: explicit installation/launcher capability; None preserves the
                   existing Linux/Decky launcher. No auto-discovery/fallback.
    release_repository: explicit owner/repo; fork builds never fall back upstream.
    update_strategy: deployment mechanism, independent of shell identity.
    """

    version: str
    asset_suffix: str
    download_dir: Path
    name: str = "unknown"
    retrobat_root: Path | None = None
    release_repository: str = RELEASE_REPOSITORY
    update_strategy: str | None = None

    def __post_init__(self):
        object.__setattr__(self, "version", str(self.version).lstrip("vV"))
        object.__setattr__(self, "download_dir", Path(self.download_dir))
        if self.retrobat_root is not None:
            object.__setattr__(self, "retrobat_root", Path(self.retrobat_root))
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", self.release_repository):
            raise ValueError("Invalid release repository")
        strategy = self.update_strategy
        if strategy is None:
            strategy = ("appimage" if self.asset_suffix.endswith(".AppImage")
                        else "decky" if self.asset_suffix == "-decky.zip" else "disabled")
        if strategy not in {"appimage", "disabled", *UPDATE_SUFFIXES}:
            raise ValueError("Invalid update strategy")
        if strategy in UPDATE_SUFFIXES and self.asset_suffix != UPDATE_SUFFIXES[strategy]:
            raise ValueError("Update strategy does not match its release asset")
        if strategy == "appimage" and self.asset_suffix not in {
                "-x86_64.AppImage", "-aarch64.AppImage"}:
            raise ValueError("Unsupported AppImage architecture")
        object.__setattr__(self, "update_strategy", strategy)


def desktop_host(version: str, download_dir: Path, system: str, machine: str,
                 distribution: str | None = None) -> HostProfile:
    """Select only artifacts that can run on this desktop.

    Windows packaging must explicitly identify NSIS versus portable; an
    unmarked build cannot safely infer that from its executable's location.
    """
    arch = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine.lower(), machine.lower())
    strategy, suffix = "disabled", ""
    if system == "Windows" and arch == "x86_64":
        strategy = {"nsis": "windows-installer", "portable": "manual"}.get(
            distribution, "disabled")
        suffix = UPDATE_SUFFIXES.get(strategy, "")
    elif system == "Linux" and arch in {"x86_64", "aarch64"}:
        strategy, suffix = "appimage", f"-{arch}.AppImage"
    return HostProfile(version, suffix, download_dir, "desktop",
                       update_strategy=strategy)


def read_update_distribution(metadata: Path, version: str) -> str | None:
    """Read the Windows build marker; missing means no automatic update."""
    import json
    if not metadata.exists():
        return None
    value = json.loads(metadata.read_text(encoding="utf-8"))
    if (not isinstance(value, dict) or value.get("version") != version
            or value.get("distribution") not in {"nsis", "portable"}):
        raise ValueError("Invalid Windows update distribution metadata")
    return value["distribution"]


def read_package_version(package_json: Path, fallback: str = "0.0.0") -> str:
    """Version from a package.json, or `fallback` if it can't be read.

    Both shells carry their own package.json and ship as separate artifacts, so
    each reads its own rather than sharing one constant.
    """
    import json

    try:
        return str(json.loads(Path(package_json).read_text()).get("version", fallback))
    except Exception:
        return fallback
