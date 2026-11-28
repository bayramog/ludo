# EMU-nosgba / #202

**unknown; native save/state implementation remains open.**
Variants: `gba`, `gba2players`. Dependencies reviewed: #5, #16, #13.

The researched generator selects configured `nosgba`/`no$gba` paths and
`no$gba.exe`, edits `NO$GBA.INI`, and can launch two machines using `/2`.
Its INI uses nonstandard double-equals settings; it does not establish save
paths or native compression/slot ownership. Two-machine saves cannot be
silently assigned to player one or inferred from a common ROM basename.

The attempted publisher reference `nocash.com/gba.htm` returned a parked
domain page, not emulator documentation. No authoritative versioned native
save/state format was established; no extension, path or N/A state claim
is guessed.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping | open | Executable/multiplayer research only; actual version/config, player identity and server mappings needed. |
| Per-game discover/upload/restore without shared-data loss | open | Output/player ownership unproven; explicit unknown refusal for both variants. |
| State slots, compression, version compatibility / N/A | open | Native format/slot/version proof absent; no N/A inference. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No device/runtime/account evidence. |
| Per-variant fixtures and live evidence | automated-only | Both variants refuse unknown layouts and preserve unrelated storage; live open. |

Sources: [pinned inventory](../sources/README.md),
[researched NO$GBA generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/NosGba.Generator.cs),
[publisher reference attempted](https://www.nocash.com/gba.htm).
See [batch evidence](../native-save-evidence.md) for command results and
source-release uncertainty. An unavailable manual is not native absence.
