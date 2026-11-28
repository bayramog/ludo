# EMU-singe2 / #219

Status: **unknown, acceptance open**. Variants: `actionmax`, `daphne: singe2`,
`singe: singe2`. Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Singe2.Generator.cs)
selects `Singe-v2.10-Windows-x86_64.exe` and configures content-local scripts,
including controls and script names such as `save`/`hscore`. A script called
`save` is not a native per-game persistence/codec contract. Persistence may be
content-specific; no universal state extension or save directory is inferred.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping per variant | open | Launch/script facts established; actual binary/hash, script persistence and title mappings absent for all three variants. |
| Owned save discovery/upload/restore | open | Script-specific ownership unresolved; whole content tree not treated as a save. |
| States, slots, compression, compatibility or native N/A | open | Native version-specific state behavior unknown; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence per variant | automated-only | All three manifest pairs exercise save/state refusal while retaining unrelated bytes; live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
