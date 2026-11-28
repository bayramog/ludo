# EMU-chihiro-gun (#163)

**Unknown: gun runtime storage/build evidence is not interchangeable with chihiro.**
Variant: `chihiro` with emulator `chihiro-gun` (no manifest core).
No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | open | Exact gun-specific binary/config/storage identity and RomM mapping are unverified. It is not silently aliased to chihiro, cxbx or xemu. |
| Discover/upload/restore without unrelated shared data | automated-only | Exact emulator selection returns unknown and refuses whole HDD/userdata/containers. Title-aware storage ownership remains open. |
| State slots/compression/version compatibility or evidenced N/A | open | No native state/versioned absence proof or cross-runtime compatibility was established. Not N/A. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No gun-runtime/Windows/live RomM execution; no process or Linux compatibility evidence. |
| Fixtures/live evidence for every variant | automated-only | chihiro/chihiro-gun is independently tested for unknown/shared-storage refusal in `test_retrobat_saves.py`. Live proof remains open. |

Sources: [pinned manifest](../sources/es_systems-8.3.1.cfg);
[RetroBat 8.3.1 chihiro template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/chihiro/settings.ini)
shows Cxbx-style storage toggles, but does not establish a gun-runtime save
contract. [Comparison Cxbx generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Cxbx.Generator.cs)
selects configured `chihiro-ds` for emulator `chihiro-gun`, separately from
normal `chihiro`. The launcher revision is **not proven to ship with 8.3.1**;
no fallback to another runtime is enabled in Ludo.

Existing shared installation/launcher/save contracts remain unchanged.
No DemulShooter/service/lifetime policy or legacy/Linux/Decky changes.
