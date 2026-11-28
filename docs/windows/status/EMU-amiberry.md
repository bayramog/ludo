# EMU-amiberry (#151)

**Implemented-automated: explicit effective roots; disk ownership remains open.**
Variants: `amiga1200`, `amiga4000`, `amiga500`, `amigacd32`, `amigacdtv`.
No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | automated-only | Reads caller-selected effective `savestate_dir`, `nvram_dir`, `saveimage_dir`; explicit final UAE/launch overrides win. Exact package build, automatic config selection, game identity and RomM mapping remain open. |
| Discover/upload/restore without unrelated shared data | automated-only | All five variants resolve explicit roots but storage capability remains unknown; shared disk/HDF/NVRAM containers cannot be bulk-restored. Per-game ownership is open. |
| State slots/compression/version compatibility or evidenced N/A | open | A comparison state monitor exists, but native names/slot translation, compression and 8.3.1 build compatibility are not established. Not N/A. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live Windows, Amiberry or RomM execution or compatible Linux pair. |
| Fixtures/live evidence for every variant | automated-only | All five manifest variants exercise synthetic effective roots, final overrides and shared-storage refusal. Flat config duplicate/MRU entries and missing-root refusal are covered. Live evidence remains open. |

Sources: [pinned RetroBat manifest](../sources/es_systems-8.3.1.cfg);
[comparison Amiberry generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Amiberry.Generator.cs)
writes `savestate_dir`, `nvram_dir` and `saveimage_dir` to
`<effective saves>/<system>/amiberry`; [comparison state monitor](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Amiberry.SaveStatesMonitor.cs)
bridges emulator states to frontend copies. **This launcher revision is not
established as the 8.3.1 binary**, so these paths are research leads, not enabled
defaults. Shared writable disks and WHDLoad data need title-aware evidence.

Existing installation/launcher/save contracts are reused for refusal; no new
parallel runtime or legacy/Linux/Decky behavior change.

Second-pass authoritative field evidence:
[Amiberry v7.0.0 `load_amiberry_settings`, directory accessors and setters](https://github.com/BlitterStudio/amiberry/blob/v7.0.0/src/osdep/amiberry.cpp)
reads these flat `key=value` fields and retains the last assignment. Repeated
unrelated MRU `Diskfile` entries are valid. `fetch_statefilepath` gives a
per-run `path_statefile` precedence over `savestate_dir`; the caller must
supply that final root in `overrides` when present. The fixture's
`saves/custom/amiberry/*` paths are **synthetic, not RetroBat defaults**.
This source tag is not asserted to be the installed Windows build. Automatic
launch/config provenance and native save/state format compatibility remain
open; root resolution alone never authorizes a restore.
