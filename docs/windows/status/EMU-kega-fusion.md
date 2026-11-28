# EMU-kega-fusion / #190

**unknown; native save/state implementation remains open.**
Dependencies reviewed: #5, #16, #13.

| Brief variant | Evidence boundary |
| --- | --- |
| mastersystem: auto, mastersystem | Both pinned launch choices; native save/state contract unknown |
| megadrive: auto, megadrive, genesis | All three pinned launch choices; native contract unknown |
| megacd: megacd, segacd | Both pinned launch choices; CD backup storage ownership unknown |
| sega32x: sega32x | Brief/pin discrepancy: pinned manifest declares no core for this emulator/system |

The researched generator runs `Fusion.exe` from the configured
`kega-fusion` directory and edits `Fusion.ini`. It selects console mode by
core arguments, but does not set save/SRAM/state destinations. Existing user
Fusion.ini and runtime-specific defaults therefore remain authoritative and
unresolved. Mega-CD internal/external backup storage cannot be bulk-copied as
an exclusive game artifact. No save extension or state-slot scheme is guessed.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping | open | Executable and mode research only; actual version/config, auto-mode resolution and server mapping needed. |
| Per-game discover/upload/restore without shared-data loss | open | Effective roots, names and CD shared-storage ownership unproven; explicit unknown refusal. |
| State slots, compression, version compatibility / N/A | open | Native/versioned format evidence not established; no N/A inference. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No runtime/device/account or cross-OS version-pair evidence. |
| Per-variant fixtures and live evidence | automated-only | All eight pinned variants plus the brief-only `sega32x` core refuse without writes; live open. |

Sources: [pinned manifest](../sources/README.md),
[researched generator and config keys](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/KegaFusion.Generator.cs).
See [batch evidence](../native-save-evidence.md) for exact research limitations
and actual verification results. Manifest membership is not native support.
