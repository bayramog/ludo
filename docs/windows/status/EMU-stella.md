# EMU-stella / #222

Status: **unknown, acceptance open**. Variant: `atari2600`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Stella.Generator.cs)
selects `Stella.exe`, passes `-baseinappdir`, edits `stella.sqlite3`, and enables
automatic slot selection. `snapsavedir` is for screenshots, **not states**.
[Stella 7.0 StateManager](https://github.com/stella-emu/stella/blob/d55b1aec0d067a4c901a6dcdf81cb8f579685659/src/common/StateManager.cxx)
uses `stateDir()/Cart_Name.st<slot>` and cycles ten slots; `Cart_Name` is a
cartridge property, not necessarily the filename or MD5. StateDir's effective
SQLite setting and cartridge-property ownership need resolution before writing.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | SQLite/portable facts established; actual state/EEPROM settings, cartridge properties, binary version/hash and mapping absent. |
| Owned save discovery/upload/restore | open | Peripheral persistence ownership unverified; no blanket native-save N/A or whole-file fallback. |
| States, slots, compression, compatibility or native N/A | open | Ten-slot property naming researched, not resolved or codec-compatible; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence | automated-only | Atari pair save/state refusal preserves unrelated bytes; native property fixtures and live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
