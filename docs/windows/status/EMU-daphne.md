# EMU-daphne (#167)

**Unknown: framefile/command overrides and native persistence need evidence.**
Variant: `daphne:daphne`. No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | open | Runtime/build, framefile game identity, .commands overrides and RomM mapping remain unverified. Hypseus/Singe are not silently substituted. |
| Discover/upload/restore without unrelated shared data | automated-only | Exact selection returns unknown and refuses shared data/container copies. Per-game NVRAM/file layout remains open. |
| State slots/compression/version compatibility or evidenced N/A | open | No versioned proof of native state absence, slot layout or compatibility; not N/A. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live Windows/Daphne/RomM session or compatible Linux runtime pair. |
| Fixtures/live evidence for every variant | automated-only | daphne/daphne selection and unknown/shared-storage refusal in `test_retrobat_saves.py`. Live proof remains open. |

Sources: [RetroBat 8.3.1 config.xml](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/daphne/config.xml)
describes frontend/game options, not a proven per-game save/state path.
[Comparison Daphne generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Daphne.Generator.cs)
resolves framefiles and per-ROM `.commands` files and has alternate runtime
paths; **this revision is not proven to ship with 8.3.1**. These launch
branches cannot be treated as proof of Daphne persistence.

No source-port/native scope expansion, shared-folder fallback, automatic save
routing, shell branching, migration or legacy/Linux/Decky behavior change.
