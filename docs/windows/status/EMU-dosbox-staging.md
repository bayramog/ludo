# EMU-dosbox-staging / #174

Status: **unknown; support remains open**. Variant: `dos`, no core.
Dependencies: #5, #16, #13; existing #9/#12/#145 contracts retained.
[Shared evidence](../runtime-save-evidence.md).

The 8.3.1 configuration template documents automount and guest drive-directory
behavior. Comparison generator loads/configures title-specific Staging settings.
Neither source establishes each game's writable guest files or exclusive HDD
ownership. Capture directories and mapper files are not game saves.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Variant established; shipped version, generated/guest config, mount graph and server identity unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | Explicit save refusal; never back up complete mounts/guest images as per-game data. |
| State slots/compression/version compatibility or native N/A | open | No versioned proof for shipped binary's native state availability/absence; N/A not asserted. |
| Windows round trips/process rejection/offline/Linux transfer | open | No native Windows evidence or compatible pair. |
| Fixtures and live evidence per variant | automated-only | Exact pinned variant and both refusals tested; guest-layout/native evidence remains open. |

Sources: [8.3.1 Staging template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/dosbox-staging/dosbox-staging.conf),
[comparison generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/DosBoxStaging.Generator.cs),
[pinned inventory](../sources/es_systems-8.3.1.cfg).
