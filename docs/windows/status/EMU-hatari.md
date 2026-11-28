# EMU-hatari / #184

Status: **implemented-automated, partial acceptance**. Variant: `atarist`, no core.
Dependencies: #5, #16, #13; existing #9/#12/#145 contracts retained.
[Shared evidence](../runtime-save-evidence.md).

8.3.1 `hatari.cfg` contains Memory autosave and writable floppy/HDD directory
settings. Comparison generator creates per-game memory captures
`<saves>/atarist/hatari/<rom-name>.sav` and `.auto.sav`, writes Memory filename
fields, and notes autosave restore depends on command-line disk/machine options.
Correspondence to the launcher shipped in 8.3.1 is unknown; therefore neither
path is installed as a default. Guest game saves may modify floppy/HDD images
or mounted directories, requiring filesystem-aware ownership.

## Established native snapshot subset (second pass)

Hatari **2.5.0** reads `[Memory] szMemoryCaptureFileName` and
`szAutoSaveFileName`. These are explicit filenames, not native numbered slots.
The engine uses identities `manual` and `auto`; these are Ludo labels for the
two configuration fields, not emulator slot numbers. Manual relative filenames
are made absolute against the runtime working directory; automatic relative
filenames are opened against that same directory. Automatic selection requires
`bAutoSave=TRUE`. Both fields must be present and nonempty; the 8.3.1 template's
empty fields refuse instead of becoming defaults.

The adapter requires `owned_state_paths[(member, slot)]` for both fields of
**every** resolved launch member, compares the selected title's paths to its
effective configuration, and rejects case-insensitive title/slot collisions
and global `hatari.sav` / `auto.sav` destinations. The inventory must come from
each title's effective configuration; supplying guessed paths is not evidence.
No arbitrary media filename becomes a snapshot filename automatically.
Only `.sav` destinations are accepted; disk images, directories and paths
overlapping runtime inputs or launch content refuse.

The native source writes a six-byte `2.5.0\0` compatibility header and CPU-core
byte, followed by emulator state and a trailing magic marker. Builds with zlib
use gzip; builds without it write raw bytes. Fixtures preserve both opaque
forms without claiming to validate the complete native snapshot or mounted
media compatibility. Exact F3 envelope/build identity remains required.
This is a source-gated explicit API, **not proof that 2.5.0 ships in 8.3.1**.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | automated-only | atarist variant, effective snapshot fields, explicit ownership and 2.5.0 source gate checked; shipped executable/hash, mounted media and server mapping unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | Save refusal; whole floppy/HDD/mounted trees not copied. Per-game guest extraction open. |
| State slots/compression/version compatibility or native N/A | automated-only | Configured manual/auto paths and opaque raw/gzip round trips covered; disabled auto, numbered slots, empty/global/shared paths refuse. Native header/load/media compatibility and launcher mirrors remain open. |
| Windows round trips/process rejection/offline/Linux transfer | open | No real Windows runtime or compatible transfer pair. |
| Fixtures and live evidence per variant | automated-only | Pinned variant, save refusal, ownership-required state refusal and explicit manual/auto snapshot fixtures tested; Windows/native loads remain open. |

Sources: [8.3.1 Hatari config](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/hatari/hatari.cfg),
[comparison snapshot/media generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Hatari.Generator.cs),
[pinned inventory](../sources/es_systems-8.3.1.cfg).

Versioned native sources:
[2.5.0 configuration fields and manual path normalization](https://github.com/hatari/hatari/blob/v2.5.0/src/configuration.c),
[working-directory path normalization](https://github.com/hatari/hatari/blob/v2.5.0/src/file.c),
[snapshot header, CPU core, gzip/raw and end marker](https://github.com/hatari/hatari/blob/v2.5.0/src/memorySnapShot.c).
[automatic snapshot capture on quit](https://github.com/hatari/hatari/blob/v2.5.0/src/main.c).
