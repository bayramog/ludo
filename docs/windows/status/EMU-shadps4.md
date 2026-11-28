# EMU-shadps4 / #216

Status: **unknown, acceptance open**. Variant: `ps4`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/ShadPS4.Generator.cs)
selects `shadPS4QtLauncher.exe` or `shadPS4.exe` (including version-specific
binary selection). It writes `user/config.json` `General.home_dir` to
`<effective saves>/ps4/shadps4/home`. Launcher/UI configuration also has
version-dependent locations. Shared home is not an exclusively owned title save.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Home setting established; actual selected binary/version/hash, effective settings and user/title mapping absent. |
| Owned save discovery/upload/restore | open | Title/user-aware extraction unknown; whole shared home restore refused. |
| States, slots, compression, compatibility or native N/A | open | Native version-specific state behavior unknown; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence | automated-only | PS4 pair save/state refusal retains unrelated bytes; live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
