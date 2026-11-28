# EMU-redream / #213

Status: **unknown, acceptance open**. Brief variant: `dreamcast: redream`;
pinned XML is emulator `redream`, system `dreamcast`, **empty core**.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Redream.Generator.cs)
selects `redream.exe`, edits `redream.cfg` and resolves an `.m3u` member before
launch. It does not configure a proven per-game save/state root. A Dreamcast VMU
must be handled with format-aware extraction; no VMU filename/location is guessed
and existing unrelated VMU contents may not be replaced wholesale.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Launch/config and playlist resolution established; installed binary/version, effective save paths and disc mapping absent. |
| Owned save discovery/upload/restore | open | Native VMU layout and title ownership need format-aware evidence; unknown gate refuses it. |
| States, slots, compression, compatibility or native N/A | open | Native state/version capabilities not established; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence | automated-only | Actual manifest pair save/state refusal preserves unrelated bytes; live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
