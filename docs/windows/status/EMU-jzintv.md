# EMU-jzintv / #189

**unknown; native save/state implementation remains open.**
Variant: `intellivision`. Dependencies reviewed: #5, #16, #13.

The pinned manifest establishes this frontend selection only. The researched
public emulatorLauncher tree did not yield a jzintv-specific generator.
The attempted author documentation at `spatula-city.org/~im14u2c/intv/`
could not be retrieved; `jzintv.org` also failed DNS lookup. Consequently
executable/version, save destinations, writable cartridge peripherals,
state filenames/slots and compatibility cannot be established here.
No claim of absent native savestates is justified.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping | open | Manifest inventory only; native configuration and explicit server mapping needed. |
| Per-game discover/upload/restore without shared-data loss | open | Output ownership unknown; resolver explicitly refuses, never copies cartridge/container roots. |
| State slots, compression, version compatibility / N/A | open | Authoritative versioned format evidence unavailable; no N/A inference. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No device/runtime/account evidence. |
| Per-variant fixtures and live evidence | automated-only | `intellivision/jzintv` fixture exercises unknown refusal and unchanged unrelated storage; live open. |

Sources: [pinned inventory and provenance](../sources/README.md),
[public launcher research revision](https://github.com/RetroBat-Official/emulatorlauncher/tree/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators),
[author reference attempted](https://spatula-city.org/~im14u2c/intv/).
See [batch evidence](../native-save-evidence.md) for verification and explicit
unknown capability gates. An unavailable website is a research gap, not proof
of unsupported native functionality.
