# EMU-bigpemu (#157)

**Unknown: EEPROM/state identity and per-game userdata ownership are unverified.**
Variants: `jaguar`, `jaguarcd` (no manifest cores). No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | open | Binary/build, per-title config precedence, game hash/CD identity and RomM mapping remain unknown. |
| Discover/upload/restore without unrelated shared data | automated-only | Both variants return unknown and refuse shared userdata/EEPROM containers; no whole-userdata restore. Exact per-game persistence remains open. |
| State slots/compression/version compatibility or evidenced N/A | open | Comparison monitor bridges userdata states and translates frontend slots, but native filenames/compression and the installed build pair remain unverified. Not N/A. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live Windows/BigPEmu/RomM or compatible Linux transfer. |
| Fixtures/live evidence for every variant | automated-only | Jaguar and JaguarCD selection plus explicit unknown/shared-storage refusal fixtures. Live evidence remains open. |

Sources: [RetroBat 8.3.1 BigPEmuConfig.bigpcfg](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/bigpemu/userdata/BigPEmuConfig.bigpcfg)
contains `PreserveCDEEPROM` / `LocalEEPROM` settings; those do not establish
safe per-title filename ownership. [Comparison generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/BigPEmu.Generator.cs)
selects `BigPEmu.exe` and uses executable-relative `userdata` for its state
monitor, with frontend slot translation. Its revision is **not established
as the 8.3.1 binary**; userdata is not promoted to a generic save directory.

Fixtures reuse existing installation/manifest and F3 refusal contracts. No
automatic routing, shell branch, migration or legacy/Linux/Decky change.
