# EMU-simple64 / #218

Status: **unknown, acceptance open**. Variant: `n64`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Simple64.Generator.cs)
selects `simple64-gui.exe`, edits `simple64-gui.ini` and `mupen64plus.cfg`,
and writes `[Core] SaveStatePath=<effective saves>/n64/state` and
`SaveSRAMPath=<effective saves>/n64/sram`; it enables `AutoStateSlotIncrement`.
Directory names do not establish native ROM-header naming, controller Pak
ownership or codec compatibility with other Mupen-derived runtimes.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Core directory settings established; actual config/version/hash, ROM identity and mapping absent. |
| Owned save discovery/upload/restore | open | Native naming/plugin storage ownership unverified; shared card fallback refused. |
| States, slots, compression, compatibility or native N/A | open | State root/increment setting known, not native slot naming/codecs or version pairs; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence | automated-only | N64 pair save/state refusal retains unrelated bytes; live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
