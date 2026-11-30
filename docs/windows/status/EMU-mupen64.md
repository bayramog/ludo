# EMU-mupen64 / #201

**unknown; native identity/naming and save/state implementation remain open.**
Variants: `n64`, `n64dd`. Dependencies reviewed: #5, #16, #13.

The researched RetroBat generator actually launches Rosalie's Mupen GUI
`RMG.exe`, creates portable configuration and edits `Config/mupen64plus.cfg`.
It proposes `[Core] SaveSRAMPath=saves/<system>/sram`.
`SaveStatePath` is either `saves/<system>/mupen64` or a local `Save/State`
repository managed by an EmulationStation state monitor. The monitor branch
sets `SaveFilenameFormat=1` and controls slot increment/selection.
The repository/monitor branch must be resolved, not guessed from emulator name.

N64 header-derived save identity and EEPROM/SRAM/FlashRAM/controller-pak
components, plus N64DD writable media, need versioned native evidence.
Libretro Mupen64Plus-Next documentation is a different runtime and cannot
prove RMG paths or shared-pak safety. No HDD/pak whole-file fallback is added.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping | open | RMG/config research only; installed version, native content identity and server mappings unresolved for both systems. |
| Per-game discover/upload/restore without shared-data loss | open | Native component names and pak/DD media ownership unproven; explicit unknown refusal. |
| State slots, compression, version compatibility / N/A | open | Monitor/direct repository and filename format depend on effective launch; slot/codec/version pairs unvalidated, no N/A claim. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No runtime/device/account evidence. |
| Per-variant fixtures and live evidence | automated-only | Both `n64` and `n64dd` refuse without modifying unrelated storage; live open. |

Sources: [pinned inventory](../sources/README.md),
[researched RMG generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/Mupen64.Generator.cs),
[state monitor](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/Mupen64.SaveStatesMonitor.cs),
[libretro-only feature documentation](https://docs.libretro.com/library/mupen64plus/).
See [batch evidence](../native-save-evidence.md). No libretro capability or
generic `.srm` assumption is inherited by this standalone emulator.
