# Windows x64 native dependency contract

This is dependency/fixture coverage, not Windows emulator support or an installer
release. Windows 11 x64 is the target. No background, tray or service policy is
introduced. RetroBat remains an inventory; native games, storefronts, source
ports and fantasy consoles are excluded.

## Payload and provenance

| Capability | Pinned input | Runtime and redistribution |
| --- | --- | --- |
| Sigil | `rommapp/argosy-sigil` `4d944241a5b446aad628a64b9b1232ae05d63188` | Package-local PE AMD64 DLL; MPL-2.0 source and notices |
| Sigil CHD/codecs | libchdr `7891cbee2e8d7967bf8b6c24f091d2c5a53d8cfc`; zlib 1.3.1, zstd 1.5.6, lzma 24.05 | Statically linked; individual licenses bundled |
| Sigil AES | tiny-AES-c `23856752fbd139da0b8ca6e471a13d5bcc99a08d` | Statically linked; Unlicense bundled |
| NSZ zstd | `zstandard==0.25.0` Windows CPython 3.11 wheel | BSD native extension; no system zstd |
| NSZ AES-CTR | `cryptography==46.0.3` Windows ABI3 wheel | OpenSSL statically linked; the downloaded binary contains `OpenSSL 3.5.4 30 Sep 2025`; Apache/BSD notices |
| 7z | `py7zr==1.1.0` plus locked codec wheels | LGPL-2.1+ py7zr; codec-specific licenses; no global 7-Zip executable |

`scripts/windows-native-requirements.txt` locks **all 14 wheels**, including
transitive dependencies, by SHA-256. `native-wheels.json` records filenames,
source version URLs, license metadata, and architecture/imports/hashes for all
52 native wheel files. `native-licenses/` preserves wheel redistribution notices;
the Sigil generator also copies them into engine package data.

The Sigil manifest records the actual DLL hash, compiler hash, imported Windows
system DLLs and recursive source pins. The committed cross-build uses Zig 0.15.2
and Windows UCRT API sets, not a separately installed VC redistributable. Wheel
extensions import Windows system DLLs, `python3.dll`/`python311.dll` and, for some
codecs, `VCRUNTIME140.dll`. **F1-05 must carry the complete official CPython x64
runtime**, including that DLL and its redistribution notices, alongside these
wheels. A global Python/VC/OpenSSL/7z installation is not the packaging contract.

Linux's existing x86-64 and aarch64 `.so` files are unchanged. Their recorded
SHA-256 values are respectively
`2634a0588cdda73113d799c2b0095f9a01327b892fe50861a23b09c471207c8a`
and `ae251331148ec8873b477dbdc5ce2bab3abbf5b898852d211933d5218c1a7d30`.
Linux keeps ctypes zstd/OpenSSL and its optional CLI extraction backend. The
older Linux bundle README's historical source receipt is not evidence of a new
Linux build. Missing Sigil logs the disabled capabilities and reinstall/override
instructions; missing NSZ/7z support reports the required dependencies.

Decky's vendor list now includes py7zr and preserves dependency redistribution
notices before stripping dist-info. Its existing cross-wheel resolver selected
py7zr 0.17.4 with pyzstd 0.18.0 for Python 3.11/3.14 on both Linux architectures;
the shared validator deliberately uses ArchiveFile link metadata available on
those older wheels rather than newer FileInfo-only fields. Native Linux imports
are gated on a matching build interpreter and cannot be asserted on macOS.

## Regeneration

Windows x64, Python 3.11, Git, CMake and an MSVC x64 developer prompt:

```powershell
python -m pip install --only-binary=:all: --require-hashes -r scripts/windows-native-requirements.txt
python scripts/build_windows_native.py
python -m pip wheel --no-deps ./engine -w sigil-build/wheels
python -m pip install --find-links sigil-build/wheels romm-sync-engine
python scripts/verify_windows_native.py
```

The generator checks out the full source pin, initializes pinned submodules,
builds every extractor with static codecs and `/MT`, runs upstream CTest, and
rejects non-system Sigil DLL imports. Commit the generated DLL, manifest and
notices together. A Windows CI rebuild is not byte-identical to the committed
cross-build: its manifest must travel with its DLL.

The committed DLL was cross-built on macOS arm64 using:

```bash
PATH="$PWD/.venv/bin:$PATH" \
ZIG_GLOBAL_CACHE_DIR="$PWD/sigil-build/zig-cache" \
ZIG_LOCAL_CACHE_DIR="$PWD/sigil-build/zig-local-cache" \
.venv/bin/python scripts/build_windows_native.py \
  --zig sigil-build/zig-aarch64-macos-0.15.2/zig
```

Zig's archive URL is
`https://ziglang.org/download/0.15.2/zig-aarch64-macos-0.15.2.tar.xz`;
SHA-256 `3cc2bab367e185cdfb27501c4b30b1b0653c28d9f73df8dc91488e66ece5fa6b`
was checked against Zig's published download index. All compiler/source/cache
files live in ignored `sigil-build/`. Cross-building does **not** execute the DLL
or upstream Windows tests.

For a deliberate wheel refresh, download the selected Windows x64 CPython 3.11
binary wheels into an empty worktree-local folder, then run
`python scripts/lock_windows_native.py <folder>`. Review all hashes, source
versions, native imports and licenses before committing. Never add a hash from
an unreviewed download just to make a failed integrity check pass.

## Extraction and evidence

Both shells use the engine's shared archive transaction. ZIP streams in checked
chunks; 7z is a child process, using packaged py7zr on Windows and a CLI when
available on Linux. Names are validated for traversal, absolute/UNC/drive paths,
Windows alternate streams/reserved names, links and case-insensitive duplicates.
Files decompress into a private sibling staging directory. A failed commit
restores overwritten files from temporary backups and removes newly made output.
Cancellation reaps the child, rolls back output and retains the source archive.
If restoring a backup is itself blocked, the backup directory is retained and
the diagnostic gives its exact recovery path; original backups are never
silently deleted by staging cleanup.
These backups are extraction-local, not a new user-data migration format.

NSZ/XCZ keeps its original until conversion succeeds and removes partial output
on corruption/cancellation. Tests use generated data and a public AES-CTR test
vector, never user ROMs or keys. No database/settings migration is introduced;
rollback is reverting these code/artifact commits, with source archives retained
after failures.

`native-deps.yml` installs the engine **wheel**, checks committed native imports,
versions and hashes, exercises fixture extraction on Windows/Linux, and rebuilds
Sigil with native upstream tests on Windows. It does not publish a release.
It has been authored but not run from this offline worktree. Exact live evidence
still required is listed in [F1-04 status](status/F1-04.md).
