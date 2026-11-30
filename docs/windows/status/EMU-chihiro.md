# EMU-chihiro (#162)

**Unknown: Cxbx-derived shared storage requires title-aware format evidence.**
Variant: `chihiro` (no manifest core). No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | open | Exact selected binary/build, storage mode, title identity and RomM mapping remain unknown; no xemu/Cxbx runtime alias is inferred. |
| Discover/upload/restore without unrelated shared data | automated-only | Explicit unknown result and whole shared HDD/userdata/container refusal. No per-title partition/directory attribution is enabled. |
| State slots/compression/version compatibility or evidenced N/A | open | Native state absence or slot/layout/version compatibility is not proven; not N/A. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No native/live RomM execution, sharing-violation or cross-OS runtime evidence. |
| Fixtures/live evidence for every variant | automated-only | chihiro/emulator=chihiro selection and explicit unknown/shared-storage refusal in `test_retrobat_saves.py`. Live proof remains open. |

Sources: [pinned manifest](../sources/es_systems-8.3.1.cfg);
[RetroBat 8.3.1 chihiro/settings.ini](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/chihiro/settings.ini)
uses Cxbx-style `gui/DataStorageToggle=0x1`, empty `DataCustomLocation`.
Those fields do not establish an exclusive save root.
[Comparison Cxbx generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Cxbx.Generator.cs)
selects configured `chihiro` separately from `chihiro-ds` and `cxbx-reloaded`.
This launcher revision is not verified as the 8.3.1 binary.

No generic card/HDD fallback, runtime aliasing, shell branch, migration or
legacy/Linux/Decky behavior change.
