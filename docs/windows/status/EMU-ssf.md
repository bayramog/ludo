# EMU-ssf / #221

Status: **unknown, acceptance open**. Variant: `saturn`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/SSF.Generator.cs)
selects `SSF64.exe` (fallback `SSF.exe`), deletes `Setting.ini` if present and
edits `SSF.ini` in its emulator directory. It does not establish exclusive
per-game backup RAM/card save paths. No guessed `Backup`/state filename or
whole Saturn RAM/card replacement is added.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Config/executable behavior researched; effective storage/version/hash and disc/title mapping absent. |
| Owned save discovery/upload/restore | open | Backup RAM/card ownership requires native format-aware evidence; unknown gate refuses it. |
| States, slots, compression, compatibility or native N/A | open | Native state/version behavior unknown; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence | automated-only | Saturn pair save/state refusal retains unrelated bytes; live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
