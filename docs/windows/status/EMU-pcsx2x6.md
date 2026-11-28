# EMU-pcsx2x6 / #206

**unknown; Namco fork-specific save/state implementation remains open.**
Variant: `namco2x6: namco2x6`. Dependencies reviewed: #5, #16, #13.

The pinned manifest lists a distinct `pcsx2x6` backend and Namco core.
The researched PCSX2 generator parameterizes its emulator directory and handles
Qt/legacy PCSX2 configurations, but does not establish the actual Namco fork's
binary/version, writable arcade storage, memory-card format or state contract.
Generic PS2 serial/card/state behavior cannot be silently reused for System
2x6. A shared card or arcade disk needs a fork-specific format-aware adapter.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping | open | Distinct manifest selection only; actual fork binary/config/game identity and server mapping unresolved. |
| Per-game discover/upload/restore without shared-data loss | open | Fork card/disk ownership unproven; explicit unknown refusal, no generic whole-card/HDD copying. |
| State slots, compression, version compatibility / N/A | open | Fork-specific filenames, native slot/codec/version evidence absent; no inherited PCSX2 support or N/A claim. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No runtime/device/account evidence. |
| Per-variant fixtures and live evidence | automated-only | Exact `namco2x6/pcsx2x6/namco2x6` selection refuses without writes; live open. |

Sources: [pinned inventory](../sources/README.md),
[generic generator research, not fork acceptance](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/Pcsx2.Generator.cs),
[PCSX2 general docs, not Namco fork evidence](https://pcsx2.net/docs/configuration/general/).
See [batch evidence](../native-save-evidence.md) for source-release uncertainty
and actual verification results. #205 and this issue remain independent.
