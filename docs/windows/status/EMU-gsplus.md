# EMU-gsplus / #183

Status: **unknown; support remains open**. Variant: `apple2gs`, core `gsplus`.
Dependencies: #5, #16, #13; existing #9/#12/#145 contracts retained.
[Shared evidence](../runtime-save-evidence.md).

Comparison generator mounts slot-specific Apple IIgs images and explicitly
uses working copies because GSplus writes back to writable mounted media.
A mutated disk image can contain multiple applications and saves; treating the
launch image as an exclusive save violates the existing F3 container contract.
The exact 8.3.1 runtime/media path and filesystem extraction are unresolved.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Exact apple2gs/gsplus core variant recorded; binary/version/hash, mounted slot/media and server mapping unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | Explicit save refusal; writable images never whole-file copied. Filesystem-aware per-game extraction remains open. |
| State slots/compression/version compatibility or native N/A | open | No versioned native state support/absence proof for shipped GSplus; no N/A claim. |
| Windows round trips/process rejection/offline/Linux transfer | open | No Windows/native or compatible pair tested. |
| Fixtures and live evidence per variant | automated-only | Exact core selection and save/state refusals tested; native disk-layout and live evidence open. |

Sources: [pinned 8.3.1 manifest](../sources/es_systems-8.3.1.cfg),
[comparison mounted-media generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/GsPlus.Generator.cs).
