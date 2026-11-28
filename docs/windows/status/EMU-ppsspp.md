# EMU-ppsspp / #209

Status: **unknown, acceptance open**. Variant: `psp`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Ppsspp.Generator.cs)
selects `PPSSPPWindows64.exe` (fallback `PPSSPPWindows.exe`), writes
`installed.txt` to `<effective saves>/psp`, and monitors
`<effective saves>/psp/PPSSPP_STATE` when frontend state support is enabled.
[PPSSPP v1.19.3 system source](https://github.com/hrydgard/ppsspp/blob/v1.19.3/Core/System.cpp)
uses a memory-stick root already named `PSP` directly (case-insensitive), rather
than adding another `PSP`. Thus this default yields `psp/SAVEDATA` and
`psp/PPSSPP_STATE`, not `psp/PSP/SAVEDATA`.
[Native state source](https://github.com/hrydgard/ppsspp/blob/v1.19.3/Core/SaveState.cpp)
names slots from `DISC_ID` plus `DISC_VERSION`, not the ROM stem, and has a fake-ID
fallback for content without disc identity.
[Frontend watcher](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Common/SaveStatesWatcher.cs)
copies/renames into a separate frontend repository; it must not be ignored.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Default roots and native naming established; actual installed.txt/config overrides, version/hash and SFO-to-RomM ownership absent. |
| Owned save discovery/upload/restore | open | Existing `folder_saves` has serial-scoped PSP packing/restoration, but this installation lacks proven exact ownership binding. Never pack the whole memory stick. |
| States, slots, compression, compatibility or native N/A | open | Native ID/version names and frontend relocation researched, not wired/tested end to end; no N/A claim or codec compatibility claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence | automated-only | PSP save/state unknown gate refuses writes and retains unrelated bytes; native ownership/relocation fixtures and live evidence remain open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
