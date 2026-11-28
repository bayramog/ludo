# EMU-play / #208

Status: **unknown, acceptance open**. Variant: `namco2x6`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Play.Generator.cs)
selects `Play.exe`, creates `portable.txt`, and configures
`Play Data Files/config.xml` beneath its emulator directory. This establishes
portable configuration, not Namco arcade save-unit/card ownership. No whole
`Play Data Files` backup is permitted as a per-game save.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Portable source facts established; installed version/hash, effective settings and arcade identity/mapping absent. |
| Owned save discovery/upload/restore | open | Namco persistence/card format requires native evidence and format-aware extraction; unknown gate refuses it. |
| States, slots, compression, compatibility or native N/A | open | Native version-specific state behavior not established; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime/device evidence. |
| Fixtures and live evidence | automated-only | Manifest pair save/state refusal retains unrelated bytes; live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
