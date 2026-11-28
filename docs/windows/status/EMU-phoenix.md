# EMU-phoenix / #207

Status: **unknown, acceptance open**. Variants: `3do`, `jaguar`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Phoenix.Generator.cs)
selects `PhoenixEmuProject.exe`, reads/writes `phoenix.config.xml`, and uses the
configured Phoenix directory as CWD. Its system configuration does not establish
exclusive per-title persistence paths. No save/state pathname, container codec
or slot scheme is inferred from the XML game launch entry.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping per variant | open | Executable/config names researched; installed hash/version, effective XML, exact game identity and mappings absent for both systems. |
| Owned save discovery/upload/restore | open | Format-aware ownership unknown; explicit unknown gate refuses whole-file storage. |
| States, slots, compression, version compatibility or native N/A | open | Native persistence/state contract not established; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live device/runtime evidence. |
| Fixtures and live evidence per variant | automated-only | Both system pairs exercise save/state refusal without changing unrelated bytes; live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
