# EMU-gopher64 / #181

Status: **unknown; support remains open**. Variant: `n64`, no core.
Dependencies: #5, #16, #13; existing #9/#12/#145 contracts retained.
[Shared evidence](../runtime-save-evidence.md).

The pinned template is under `portable_data/config/config.json`; it does not
establish per-game save naming. Comparison launcher creates `portable.txt`,
uses native `portable_data/data/saves`, and copies saves to/from
`<saves>/n64/gopher64` by timestamps. Native states live in
`portable_data/data/states` with frontend monitoring. Choosing one mirror
without understanding this lifecycle can resurrect stale progress. Native
game identity, save components and state naming remain unresolved.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | n64 variant and portable template recorded; shipped binary/hash, game identity and server mapping unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | Explicit save refusal; no broad portable-data/mirror copy. Per-game components and mirror ownership remain open. |
| State slots/compression/version compatibility or native N/A | open | Comparison frontend slot repository does not prove native filename/hash/codec compatibility; no N/A claim. |
| Windows round trips/process rejection/offline/Linux transfer | open | No native Windows or compatible Linux pair. |
| Fixtures and live evidence per variant | automated-only | Pinned variant and save/state refusals tested; native identity/mirror and Windows fixtures open. |

Sources: [8.3.1 portable config](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/gopher64/portable_data/config/config.json),
[comparison generator and mirror copies](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Gopher64.Generator.cs),
[pinned inventory](../sources/es_systems-8.3.1.cfg).
