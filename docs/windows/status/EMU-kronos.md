# EMU-kronos / #191

**unknown; native save/state implementation remains open.**
Variant: `saturn`. Dependencies reviewed: #5, #16, #13.

The researched generator edits `kronos.ini` `[1.0]`:
`General\SaveStates` proposes `saves/saturn/kronos/sstates`,
`Memory\Path` proposes `saves/saturn/kronos/bkram.bin`.
These depend on the launcher's configured `saves` root. `bkram.bin` is not
proved exclusive per-game storage and must never be restored wholesale.
Native state naming, serial/disc identity and the installed runtime version
remain unknown. Libretro Kronos documentation confirms features of the
**libretro core**, not this standalone Windows executable or its paths.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping | open | Config-key research only; deployed generator, binary/version, disc identity and server mapping needed. |
| Per-game discover/upload/restore without shared-data loss | open | Backup RAM requires a format-aware extraction/merge adapter; current resolver refuses unknown shared storage. |
| State slots, compression, version compatibility / N/A | open | Source-backed standalone names/slots/codec/version pair not established; core docs cannot substitute; no N/A claim. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No Windows runtime/account or cross-OS evidence. |
| Per-variant fixtures and live evidence | automated-only | `saturn/kronos` unknown-refusal fixture preserves unrelated sentinel; live open. |

Sources: [pinned inventory](../sources/README.md),
[researched native generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/Kronos.Generator.cs),
[libretro-only documentation](https://docs.libretro.com/library/kronos/).
See [batch evidence](../native-save-evidence.md) for release correspondence
uncertainty, contract reuse and verification. Proposed roots are not support.
