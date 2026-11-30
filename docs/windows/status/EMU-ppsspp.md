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

Second-pass native evidence:
[SaveState.h](https://github.com/hrydgard/ppsspp/blob/v1.19.3/Core/SaveState.h)
fixes `NUM_SLOTS=5`; SaveState.cpp generates
`<DISC_ID>_<DISC_VERSION>_<slot>.ppst` for slots 0-4, with a corresponding `.jpg`.
Its fake-ID branch is not a valid substitute for established content ownership.
[Windows InitMemstickDirectory](https://github.com/hrydgard/ppsspp/blob/v1.19.3/Windows/main.cpp)
also proves `installed.txt` alone is **not effective-root evidence**: empty or
unreadable contents can fall back to `Documents/PPSSPP`; an undetectable Documents
root selects executable-local `memstick`, and creation/write failures can select
Documents again. Already-initialized native paths can bypass that selection.
The earlier `psp/SAVEDATA` / `psp/PPSSPP_STATE` locations describe successful
launcher/native selection, not a universal runtime guarantee. This pass does not
probe user Documents or perform test writes to learn native permissions.
Until observed native root, exact SFO identity and paired frontend relocation
are bound, both operations retain their explicit unknown gate. Adding a guessed
`installed.txt`-only file adapter would risk stale/wrong storage.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Default roots and native naming established; actual installed.txt/config overrides, version/hash and SFO-to-RomM ownership absent. |
| Owned save discovery/upload/restore | open | Existing `folder_saves` has serial-scoped PSP packing/restoration, but this installation lacks proven exact ownership binding. Never pack the whole memory stick. |
| States, slots, compression, compatibility or native N/A | open | Five slots, exact ID/version filename and JPG pairing established. Effective native-root fallback, frontend relocation and codec/load compatibility remain unresolved; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence | automated-only | PSP save/state unknown gate refuses writes and retains unrelated bytes; native ownership/relocation fixtures and live evidence remain open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
