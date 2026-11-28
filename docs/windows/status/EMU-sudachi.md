# EMU-sudachi / #223

Status: **unknown, acceptance open**. Variant: `switch`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Sudachi.Generator.cs)
selects `sudachi.exe`, edits `user/config/qt-config.ini`, and writes
`Data%20Storage` NAND/SDMC directory settings to `<emulator directory>/user/nand`
and `user/sdmc` with default flags disabled. This is **not** evidence for
`<effective saves>/switch/sudachi`. Shared NAND and account/title ownership must
be resolved natively rather than copied via another Switch runtime's heuristics.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Portable directory settings established; actual Qt settings/version/hash, user/title mapping absent. |
| Owned save discovery/upload/restore | open | Account/title-aware NAND extraction unverified; whole NAND/container fallback refused. |
| States, slots, compression, compatibility or native N/A | open | Native version-specific state behavior unknown; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence | automated-only | Switch pair save/state refusal retains unrelated bytes; live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
