# EMU-cxbx (#166)

**Unknown: storage toggle/defaults and title-owned data are unverified.**
Variants: `chihiro`, `xbox` (no manifest cores). No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | open | Exact Cxbx build/storage mode, XBE/title identity and RomM mapping remain unknown. No fallback to xemu or another Chihiro runtime. |
| Discover/upload/restore without unrelated shared data | automated-only | Both selections return unknown and refuse whole shared HDD/userdata/containers. Per-title format-aware selection is open. |
| State slots/compression/version compatibility or evidenced N/A | open | Exact native state capability, slots and version compatibility are not established. No N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live Windows/Cxbx/RomM or compatible Linux transfer evidence. |
| Fixtures/live evidence for every variant | automated-only | chihiro/cxbx and xbox/cxbx independently test unknown/shared-storage refusal. Live proof remains open. |

Sources: [RetroBat 8.3.1 cxbx-reloaded/settings.ini](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/cxbx-reloaded/settings.ini)
sets `gui/DataStorageToggle=0x1`, empty `DataCustomLocation`. The numeric
toggle alone is not evidence of an exclusive per-title directory or safe
partition mapping. [Comparison Cxbx generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Cxbx.Generator.cs)
uses configured `cxbx-reloaded` / `cxbx-r` paths, separate from Chihiro variants.
Its revision is not established as the RetroBat 8.3.1 binary.

No guessed storage default, generic shared-disk restore, runtime alias,
installation-wide promotion, migration or legacy/Linux/Decky change.
