# EMU-teknoparrot / #225

Status: **unknown, acceptance open**. Brief variants: `chihiro: chihiro`,
`lindbergh`, `namco2x6: pcsx2x6`, `namco3xx: namco3xx`, `teknoparrot`,
`triforce: triforce`. The pinned XML uses **empty core** for the last pair.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/TeknoParrot.generator.cs)
uses profile-specific executable/configuration paths and per-game XML data.
These six hardware groups are not a single native save format. No common
memory-card/HDD/NVRAM/profile persistence directory or state extension can be
established from this launcher; no entire profile/content tree is synchronized.
The hardware scope gate does not authorize unrelated native/storefront games.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping per variant | open | Profile-dependent launcher researched; each profile's actual native binary/version/hash, storage config and arcade mapping absent. |
| Owned save discovery/upload/restore | open | All six require profile-specific ownership/format evidence; whole card/HDD/container fallback refused. |
| States, slots, compression, compatibility or native N/A | open | No universal state contract established; each variant remains unknown, no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence for any variant. |
| Fixtures and live evidence per variant | automated-only | All six manifest pairs exercise save/state refusal while preserving unrelated bytes; live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
