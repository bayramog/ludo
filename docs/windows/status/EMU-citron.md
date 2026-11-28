# EMU-citron (#165)

**Unknown: mutualized paths and Switch account/title containers require proof.**
Variant: `switch` (no manifest core). No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | open | Installed build, generated custom-save settings, selected UUID/account/title ID and RomM mapping remain unverified. |
| Discover/upload/restore without unrelated shared data | automated-only | Unknown result and whole NAND/userdata/shared-root refusal. Existing Eden/Sigil formats are not assumed compatible with Citron; no bulk restore. |
| State slots/compression/version compatibility or evidenced N/A | open | No versioned native-state absence or complete layout/compatibility proof; not N/A. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live Switch-runtime/Windows/RomM session or proven Linux build pair. |
| Fixtures/live evidence for every variant | automated-only | switch/citron selection and unknown/shared-storage refusal fixture. Live proof remains open. |

Sources: [RetroBat 8.3.1 qt-config.ini](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/citron/user/config/qt-config.ini)
has blank NAND/SDMC paths and disabled/blank `global_custom_save_path`.
Therefore neither the native default nor a shared Switch root is established.
[Comparison Citron generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Citron.Generator.cs)
enables `global_custom_save_path=<effective saves>/switch/` only with
`yuzu_mutualize`; otherwise disables it. **This revision is not proven to ship
with 8.3.1**. Even an explicit shared root would not establish per-title/account
container ownership.

No generic NAND copy, automatic Eden adapter reuse, capability promotion,
shell branching, settings migration or legacy/Linux/Decky change.
