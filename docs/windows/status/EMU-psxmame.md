# EMU-psxmame / #211

Status: **unknown, acceptance open**. Variant: `zinc`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/PSXMame.Generator.cs)
selects `mame.exe` in the PSXMame directory. It supplies `-nvram_directory`
`<effective saves>/psxmame/nvram` and `-state_directory`
`<effective saves>/psxmame/states`, and edits `mame.ini` / `ini/<game>.ini`.
Driver/set identity is not necessarily a RomM filename; ordinary MAME layouts
are not assumed to prove this fork's per-driver format.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | CLI roots established; installed fork/version/hash, effective game config and driver mapping absent. |
| Owned save discovery/upload/restore | open | Driver-scoped NVRAM ownership unresolved; no whole-tree fallback. |
| States, slots, compression, compatibility or native N/A | open | State root only; driver support/naming/codec and compatibility unknown, no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence | automated-only | Zinc pair save/state refusal retains unrelated bytes; live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
