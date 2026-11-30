# Windows x64 packaging contract (F1-05)

These are build candidates, not completed Windows 11 support acceptance.
F1-04 native Sigil/NSZ dependency acceptance and live device evidence are open.
No tray, service, login task or external-launch/background lifetime policy is
introduced. The desktop backend still belongs to the open window; the reused
F1-03 owner-pipe/Job Object changes only make that existing lifetime reliable.

## Build and artifacts

Build on Windows x64 with Python 3.13 and Node 22, from the tag checkout:

```powershell
cd desktop
npm ci
npm run dist:windows
python tools/check-windows-packages.py
```

Both `release/Ludo-v<version>-win-x64-setup.exe` and
`release/Ludo-v<version>-win-x64-portable.zip` are built from the same staged
runtime. The NSIS installer is one-click, strictly per-user and non-elevating;
there is no all-users mode, even for administrators. Default location is
`%LOCALAPPDATA%\Programs\Ludo`; silent `/D=<directory>` installs can select a
different executable directory.
It never launches automatically after installation. The ZIP is an ordinary
archive, not a self-extracting installer: extract the entire directory and run
`Ludo.exe`. No system Python, Node, Git, pip or globally installed archive binary
is needed at runtime. These candidates are unsigned; SmartScreen/signing evidence
is not provided.
Packaging requires a clean checkout so the provenance commit identifies the
shipped source; local generated build directories are discarded.
Artifact checks require a disposable Windows account with no existing Ludo
installation. They modify that account's NSIS registry and shortcuts; redirecting
HOME/APPDATA does not create a new Windows account. The checker refuses to run
over an existing per-user or all-users Ludo installation.
Missing or incomplete artifacts fail with their paths and a reminder to resolve
the `dist:windows` build errors first; artifact checks cannot repair a failed
runtime dependency install.

`windows-packages.yml` builds/tests candidates without publishing.
`release.yml` builds both from the release tag and refuses publication if either
is absent or under 1 MB. Existing Decky and Linux assets remain required.
`dist:windows` always uses `--publish never`; publication belongs to release CI.
The Windows HostProfile rejects in-app update checks/downloads/apply calls with
an explicit manual-update message, so neither the Decky nor AppImage updater
can run for these packages.
Version comes from desktop/package.json, must equal Decky's version, and release
CI checks both against the tag, including manual dispatch.

## Executable and data layout

| Location | Contents / policy |
| --- | --- |
| Package root | `Ludo.exe`, Electron runtime/DLLs and Chromium redistribution notices |
| `resources/app.asar` | Electron shell and matching package version |
| `resources/python` | CPython 3.13.7 Windows amd64 embeddable distribution |
| `resources/python/Lib/site-packages` | Shared engine/backend and hash-locked Windows wheels |
| `resources/app-src/desktop` | HTTP server, Windows lifetime helper, matching package.json and built UI |
| `resources/notices` | Ludo/Python/package licenses, requirements hashes and provenance.json |
| `%LOCALAPPDATA%\ludo` | Machine state and default profile settings, encryption key and cache |
| `%LOCALAPPDATA%\ludo\profiles\<id>` | Additional profiles |
| `%APPDATA%\ludo-desktop` | Electron UI storage; unchanged application identity |
| User-selected ROM/save roots | Retained verbatim in settings, never owned/deleted by installer |

Existing `%USERPROFILE%\.config\ludo` remains authoritative when present, as in
F1-01; nothing is silently moved. Default downloads remain under the user's
`Ludo` directory, or an existing `RomMSync` directory. Both package forms use
these same roots. Runtime resources are never a writable data root; Python's
isolated `python313._pth` is relative to its executable, not CWD, and excludes
ambient Python paths/site packages. The shell passes `-B` to prevent Python
bytecode writes into the runtime. It ignores an external `ROMM_PYTHON`
in packaged Windows runs.

**Portable means executable relocation, not credential portability.** Moving the
ZIP on the same device reuses the same user's state. A different account/device
must pair again; do not distribute settings/key files in the ZIP. User-selected
absolute ROM/save paths do not get rewritten on relocation. Update external
shortcuts manually if the executable moves.

## Upgrade, uninstall, recovery and rollback

Close Ludo before replacement, upgrade or rollback. Back up the entire active
state root (including profiles and encryption keys), Electron UI storage, and
selected ROM/save roots before changing versions. Keep that backup private and
on the same device/account. Do not mix an old settings.ini with a new key.

Installer upgrades replace only application files. NSIS
`deleteAppDataOnUninstall: false` retains UI storage; no uninstall hook targets
the engine state or selected data roots. Uninstall is not a data purge. For ZIP
upgrades, extract into a new directory and retain the old directory until the
smoke check passes; do not merge runtimes from different versions. Return to the
old directory for executable rollback.

This issue adds no settings schema migration. F1-01's existing legacy-root,
literal UTF-8 and atomic replace contracts remain authoritative. Its tests
exercise failed writes and preservation of the previous file. If a newer release
changes the schema, a downgrade requires restoring its matching **complete**
private pre-upgrade state backup; cross-version downgrade compatibility is not
assumed. Do not restore over an active writer. ROM/save restoration is separate
from application rollback.

CI tests same-version NSIS install/reinstall/uninstall, unchanged selected paths
and ROM/save/UI-state fixtures, a private state backup, and return to the retained ZIP. This is
**not** evidence for different-version upgrade/rollback. Live acceptance must
record two real versions, backup/restore and injected failed-write recovery.
The executable checks seed actual `ludo://app` localStorage in the initial ZIP,
then require it after relocation, NSIS installation and uninstall/return to ZIP;
an arbitrary retained file alone is not UI-storage evidence.

## Dependency integrity and redistribution

The Python ZIP is pinned to python.org with SHA-256
`f6cca216a359be84797cabb54149ce5e062afb16cc7567eb7fc51cacb2d86b65`.
The build verifies cached and fresh downloads and removes failed partial files.
`desktop/tools/windows-requirements.txt` locks each Windows CPython 3.13 runtime
wheel with its SHA-256; pip requires hashes and binary wheels. The engine/app are
non-editable installs from the recorded commit, never runtime pip installs.
The build rejects local embedded release credentials. No Linux Sigil `.so`
is shipped in Windows packages.

`resources/notices/provenance.json` records version, commit, interpreter URL
and hash, Electron version, Python distribution versions/source URLs/licenses
and SHA-256 of staged files. The renderer's React, scheduler, icon, PDF and Inter
font notices also ship, with source URLs and integrity from package-lock.json.
The tag is recorded only when `v<version>` actually points at the source commit;
untagged branch candidates record `null`, not a manufactured release tag.
Native wheels include their DLLs; build verification
uses the actual embedded interpreter to import them and round-trip AES, zstd and
an encrypted 7z fixture, plus encode a pairing QR. Missing redistribution notices
fail the build. Electron's root license files accompany both artifacts.
Windows Sigil/NSZ and transitive-DLL acceptance remain F1-04 gates; native games,
storefronts, source ports and fantasy consoles are not implied by these builds.
The RetroBat manifest remains an inventory, not support evidence.

To refresh the generated requirements lock, use uv's target-aware resolver from
the repository root (generated here with uv 0.13.1; install with
`python -m pip install uv==0.13.1`). It resolves both wheel compatibility and
dependency markers for Windows x64 CPython 3.13, even on macOS/Linux.
`pip download --platform` alone still evaluates dependency markers for the host
OS and can omit Windows-only dependencies such as qrcode's colorama.
Include the engine project metadata so its Windows-specific cryptography,
py7zr and zstandard pins are respected, along with the desktop transport
requirements. Review the generated versions, hashes and licenses:

```bash
uv pip compile engine/pyproject.toml desktop/backend/requirements.txt \
  --python-version 3.13 --python-platform x86_64-pc-windows-msvc \
  --only-binary :all: --generate-hashes --no-annotate \
  --output-file desktop/tools/windows-requirements.txt
```

The generated header records the exact regeneration command. The resolver may
include hashes for multiple release wheels; the native build still accepts
only compatible binary wheels and requires their hashes. uv is only a lock
maintenance tool, not a builder or runtime dependency.
Re-run the native embedded-runtime and artifact checks after every pin change.

The native artifact checker also launches each shipped `Ludo.exe` through
Playwright's Electron driver, renders the actual bundled UI, calls the real
backend RPC and exits through the preload bridge. Node/Playwright remain builder
test tools; the application and backend receive a PATH without Node/Python/Git.
This Windows executable test has not run on the macOS implementation host.
