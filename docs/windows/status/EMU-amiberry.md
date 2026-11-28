# EMU-amiberry (#151)

**Unknown: generator/config precedence and disk ownership need release evidence.**
Variants: `amiga1200`, `amiga4000`, `amiga500`, `amigacd32`, `amigacdtv`.
No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | open | Exact package build, generated UAE/WHDLoad config, per-game overrides and RomM mapping are unverified. |
| Discover/upload/restore without unrelated shared data | automated-only | All five variants explicitly remain unknown; shared disk/HDF/NVRAM containers cannot be bulk-restored. Per-game paths and ownership are open. |
| State slots/compression/version compatibility or evidenced N/A | open | A comparison state monitor exists, but native names/slot translation, compression and 8.3.1 build compatibility are not established. Not N/A. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live Windows, Amiberry or RomM execution or compatible Linux pair. |
| Fixtures/live evidence for every variant | automated-only | All five manifest variants have unknown/shared-storage refusal fixtures in `test_retrobat_saves.py`. Live evidence remains open. |

Sources: [pinned RetroBat manifest](../sources/es_systems-8.3.1.cfg);
[comparison Amiberry generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Amiberry.Generator.cs)
writes `savestate_dir`, `nvram_dir` and `saveimage_dir` to
`<effective saves>/<system>/amiberry`; [comparison state monitor](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Amiberry.SaveStatesMonitor.cs)
bridges emulator states to frontend copies. **This launcher revision is not
established as the 8.3.1 binary**, so these paths are research leads, not enabled
defaults. Shared writable disks and WHDLoad data need title-aware evidence.

Existing installation/launcher/save contracts are reused for refusal; no new
parallel runtime or legacy/Linux/Decky behavior change.
