# EMU-nosgba / #202

**unknown; native save/state implementation remains open.**
Variants: `gba`, `gba2players`. Dependencies reviewed: #5, #16, #13.

The researched generator selects configured `nosgba`/`no$gba` paths and
`no$gba.exe`, edits `NO$GBA.INI`, and can launch two machines using `/2`.
Its INI uses nonstandard double-equals settings; it does not establish save
paths or native compression/slot ownership. Two-machine saves cannot be
silently assigned to player one or inferred from a common ROM basename.

The first-pass publisher reference `nocash.com/gba.htm` returned a parked
domain. The second pass recovered the author's current `problemkaputt.de`
site: it lists 3.06 (14 April 2025), and the debugger overview explicitly
documents file-backed snapshots and linked GBA multiplayer.
The publisher changelog records `.SAV` cartridge battery/EEPROM storage,
SAV/SNA compression options and snapshots including multiple machines.
This settles native save/state existence, not this RetroBat installation's
version, effective output paths, snapshot filename/slot convention or
per-player ownership. Those facts still block adapter activation.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping | open | Executable/multiplayer research only; actual version/config, player identity and server mappings needed. |
| Per-game discover/upload/restore without shared-data loss | open | Output/player ownership unproven; explicit unknown refusal for both variants. |
| State slots, compression, version compatibility / N/A | open | Publisher documents snapshots and SAV/SNA compression history; actual version/paths/slots and multi-player ownership unresolved; no N/A claim. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No device/runtime/account evidence. |
| Per-variant fixtures and live evidence | automated-only | Both variants refuse unknown layouts and preserve unrelated storage; live open. |

Sources: [pinned inventory](../sources/README.md),
[researched NO$GBA generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/NosGba.Generator.cs),
[current publisher downloads/version](https://problemkaputt.de/gba.htm),
[publisher snapshot/multiplayer overview](https://problemkaputt.de/gba-dev.htm),
[publisher versioned change history](https://problemkaputt.de/gbanew.htm).
See [batch evidence](../native-save-evidence.md) for command results and
source-release uncertainty. An unavailable manual is not native absence.
