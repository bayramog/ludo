# EMU-m2emulator / #193

**unknown; native save/state implementation remains open.**
Variants: `model2: multicpu`, `model2: singlecpu`.
Dependencies reviewed: #5, #16, #13.

The researched generator selects `emulator_multicpu.exe` or `emulator.exe`
from the configured `m2emulator` directory, copies the selected/parent ROM
to its local `roms` directory and configures the runtime. It does not establish
save/state output roots, per-game NVRAM ownership, names or a native state-slot
contract. Its copy of a ROM is not a save artifact; emulator-directory
backup/restore would risk other titles' data.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping | open | Both executable selections researched; installed version/config, parent/set identity and server mapping unresolved. |
| Per-game discover/upload/restore without shared-data loss | open | Effective NVRAM/storage contract unproven; explicit unknown refusal, no directory copying. |
| State slots, compression, version compatibility / N/A | open | Versioned native state evidence absent; no N/A inference from the generator. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No runtime/device/account evidence. |
| Per-variant fixtures and live evidence | automated-only | Both CPU variants refuse unknown layouts without changing unrelated storage; live open. |

Sources: [pinned inventory](../sources/README.md),
[researched Model2 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/Model2.Generator.cs).
See [batch evidence](../native-save-evidence.md) for the research pin and
verification gaps. No emulator binary or proprietary ROM was obtained.
