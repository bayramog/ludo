# EMU-project64 / #210

Status: **unknown, acceptance open**. Variants: `n64`, `n64dd`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Project64.Generator.cs)
selects `Project64.exe`, configures `Config/Project64.cfg`, and sets
`Native Save Directory` / `Instant Save Directory` selected paths to
`<effective saves>/<system>/project64` and its `sstates` child. Texture/cache
paths are not saves. Native ROM-header naming and disk/plugin persistence are
not established by these directory settings.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping per variant | open | Both source directory variants established; actual config/version/hash and ROM-header/mapping evidence absent. |
| Owned save discovery/upload/restore | open | File/card/disk ownership needs native format evidence; unknown gate refuses both variants. |
| States, slots, compression, compatibility or native N/A | open | Instant-state root established, not its naming/slots/codec/version compatibility; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence per variant | automated-only | Both pairs exercise save/state refusal and preserve unrelated bytes; live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
