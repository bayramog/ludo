# EMU-altirra (#150)

**Unknown: no evidenced per-game Windows storage adapter is enabled.**
Variants: `atari5200`, `atari800`, `xegs` (no manifest cores).
No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | open | Manifest variants are retained; installed executable/version, portable profile selection, mounted images and RomM mapping are unverified. |
| Discover/upload/restore without unrelated shared data | automated-only | Every variant returns an explicit unknown storage result; whole disk/H: device/container saves are refused by shared adapter contracts. Per-game locations and disk-write ownership remain open. |
| State slots/compression/version compatibility or evidenced N/A | open | Exact paths, native slot naming, embedded media and version compatibility were not established; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No native or live RomM execution; generic byte-envelope tests do not prove Altirra support. |
| Fixtures/live evidence for every variant | automated-only | `test_retrobat_saves.py` exercises all three manifest selections and unknown/shared-storage refusal. Live evidence remains open. |

Sources: [RetroBat 8.3.1 Altirra.ini](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/altirra/Altirra.ini)
contains machine/profile and mounted-image settings, not an established
exclusive save/state naming contract. [Comparison Altirra generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Altirra.Generator.cs)
selects `Altirra64.exe` / `Altirra.exe`, supplies `/portable`, `/skipsetup`
and machine/profile options. Its revision is not proven to ship with 8.3.1;
these are executable candidates, not a verified installed version or save root.

No generic directory fallback or shell branching was introduced. Existing
F2 launcher selection and F3 identity/ownership gates remain authoritative.
Linux/Decky behavior, settings and lifetime policy are unchanged.
