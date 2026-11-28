# EMU-raine / #212

Status: **unknown, acceptance open**. Variants: `neogeo`, `neogeocd`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Raine.Generator.cs)
selects `raine.exe` (fallback `raine32.exe`), edits
`config/raine32_sdl.cfg`, and forces `[neogeo] shared_saveram=0`. It sets
ROM/BIOS/screenshot directories, not a demonstrated effective save/state root.
Disabling shared saveram does not establish native filenames or Neo Geo CD
memory-card ownership.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping per variant | open | Config/source setting established; installed version/hash, save path overrides, short names and mappings unknown. |
| Owned save discovery/upload/restore | open | Both native ownership schemes require evidence; unknown gate refuses copying shared storage. |
| States, slots, compression, compatibility or native N/A | open | Native roots/slots/codec unverified; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence per variant | automated-only | Both system pairs exercise save/state refusal without unrelated-byte changes; live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
