# EMU-stella / #222

Status: **implemented-automated, acceptance partial**. Variant: `atari2600`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Stella.Generator.cs)
selects `Stella.exe`, passes `-baseinappdir`, edits `stella.sqlite3`, and enables
automatic slot selection. `snapsavedir` is for screenshots, **not states**.
[Stella 7.0 StateManager](https://github.com/stella-emu/stella/blob/d55b1aec0d067a4c901a6dcdf81cb8f579685659/src/common/StateManager.cxx)
uses `stateDir()/Cart_Name.st<slot>` and cycles ten slots; `Cart_Name` is a
cartridge property, not necessarily the filename or MD5.

Second-pass correction: in **Stella 7.0**, states and NVRAM are **not SQLite
directory overrides**.
[OSystem::setConfigPaths](https://github.com/stella-emu/stella/blob/d55b1aec0d067a4c901a6dcdf81cb8f579685659/src/emucore/OSystem.cxx)
fixes them to `<base>/state` and `<base>/nvram`.
[Windows base selection](https://github.com/stella-emu/stella/blob/d55b1aec0d067a4c901a6dcdf81cb8f579685659/src/os/windows/OSystemWINDOWS.cxx)
and the pinned generator's `-baseinappdir` make that base the selected executable
directory. Moving/configuring the `stella` launcher folder moves both roots;
`snapsavedir`, `userdir` and an invented SQLite `statedir` do not.

[Console](https://github.com/stella-emu/stella/blob/d55b1aec0d067a4c901a6dcdf81cb8f579685659/src/emucore/Console.cxx)
passes the effective cartridge name to native cartridge NVRAM implementations.
[CTY EEPROM](https://github.com/stella-emu/stella/blob/d55b1aec0d067a4c901a6dcdf81cb8f579685659/src/emucore/CartCTY.cxx)
uses `<Cart_Name>_eeprom.dat`;
[FA2 flash](https://github.com/stella-emu/stella/blob/d55b1aec0d067a4c901a6dcdf81cb8f579685659/src/emucore/CartFA2.cxx)
uses `<Cart_Name>_flash.dat`. These two cartridge formats have scoped file rules.
AtariVox/SaveKey instead share `atarivox_eeprom.dat` / `savekey_eeprom.dat`
(Console and [QuadTari](https://github.com/stella-emu/stella/blob/d55b1aec0d067a4c901a6dcdf81cb8f579685659/src/emucore/QuadTari.cxx)).
Those formats, whole NVRAM and even a CTY name colliding with either shared
filename are explicitly refused, regardless of an exclusive flag.

The existing `native_file_adapter` requires exact `7.0` versions, the caller-evidenced
effective `native_name` (including multicart suffix), and exclusive ownership.
It never infers a cartridge property/type from a ROM basename. Property/type
collection, actual binary/hash and RomM binding remain unwired; this is a fixture
entry point, not a globally enabled runtime. No SQLite database is rewritten.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | automated-only | Configured executable folder and source-fixed state/NVRAM paths resolve; exact version/property evidence required. Live cartridge/type collection, binary hash and mapping remain open. |
| Owned save discovery/upload/restore | automated-only | CTY/FA2 exact files pack/restore with recovery backups; shared AtariVox/SaveKey refused. Network/backend wiring remains open; no blanket save N/A. |
| States, slots, compression, compatibility or native N/A | automated-only | Every slot 0-9 uses effective Cart_Name; opaque bytes round-trip. No native codec/load or cross-OS claim; different versions/OS refused. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence | automated-only | Atari pair covers all slots, both owned cartridge formats, shared EEPROM sentinels, name/slot/version refusal, launcher override and misleading SQLite settings. Live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
