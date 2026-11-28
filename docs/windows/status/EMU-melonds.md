# EMU-melonds / #198

**implemented-automated, partial; no Windows support claim.**
Variant: `nds`. Dependencies reviewed: #5, #16, #13.

melonDS 1.0 `EmuInstance` names direct cartridge saves `<stem>.sav` and
numbered states `<stem>.ml1` through `.ml8`. The resolver reads
`Instance0.SaveFilePath` and `Instance0.SavestatePath` from `melonDS.toml`.
The researched generator proposes `saves/nds` and
`saves/nds/melonds/sstates`; these are not fallback paths. The source GUI's
user-named `.mln` states have no fixed per-game identity and remain open.

DSi mode/NAND, SD/DLDI containers, SRAM relocation and multiple configured
instances are refused. `Savestate.RelocSRAM` can create a state-associated
save file rather than the normal cartridge save; copying only one member would
not establish a complete round trip. ZIP member selection and `.bin` NAND
launches are also unresolved, never treated as ordinary NDS cartridges.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, config, identity, RomM mapping | automated-only | Source pinned to 1.0; generator names `melonDS.exe`; explicit config/member/version. Installed binary, live config and server mapping open. |
| Per-game discover/upload/restore; preserve unrelated storage | automated-only | Cartridge `.sav` and state envelope round trips, backups and unrelated-card sentinel. Shared containers refused; real upload and production wiring open. |
| Slots, compression and version compatibility / native N/A proof | automated-only | Slots 1-8 from source GUI, opaque byte preservation and exact-version envelope rejection. Native headers/codec loading, arbitrary `.mln`, firmware save and relocation remain open; no N/A claim. |
| Windows round trips, process-active refusal, offline recovery, Linux transfer | open | No device, running emulator, real account or proven cross-OS pair. |
| Fixtures and live evidence per variant; unknown behavior open | automated-only | `nds` fixture plus DSi/NAND, SD, multiplayer, relocation, archive and writer refusals. Live evidence remains open. |

Sources: [melonDS 1.0 filenames, instance suffixes and NAND](https://github.com/melonDS-emu/melonDS/blob/1.0/src/frontend/qt_sdl/EmuInstance.cpp),
[numbered slots and user-file dialog](https://github.com/melonDS-emu/melonDS/blob/1.0/src/frontend/qt_sdl/Window.cpp),
[config schema/defaults](https://github.com/melonDS-emu/melonDS/blob/1.0/src/frontend/qt_sdl/Config.cpp),
[native serialization](https://github.com/melonDS-emu/melonDS/blob/1.0/src/Savestate.cpp),
[researched generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/MelonDS.Generator.cs).

See [shared evidence and verification](../native-save-evidence.md) for the
manifest pin, unverified launcher correspondence, opt-in seam and recovery
limits. See the second-pass verification: all shared adapter cases now pass;
the full engine suite retains six inherited macOS failures.
