# EMU-exodos / #178

Status: **unknown; support remains open**. Variants: `exodos`, `exowin3x`,
`exowin9x`, all without core IDs. Dependencies: #5, #16, #13; existing
#9/#12/#145 contracts retained. [Shared evidence](../runtime-save-evidence.md).

Pinned inventory classifies these collection shortcuts as review-needed.
Comparison ExoDOS generator handles collection/title-specific launches, not a
uniform emulator save root. Each title must first prove DOS/Windows **guest
hardware emulation**, excluding native host games. Guest files, shared HDDs,
mounts and per-title launcher configuration then need explicit ownership.
No generic shortcut-stem save filename or uniform savestate support is inferred.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | All three manifest variants recorded; actual guest runtime/config and title/server mapping unresolved per shortcut. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | All three save paths refuse; no complete collection, guest tree or disk image copies. Per-title extraction remains open. |
| State slots/compression/version compatibility or native N/A | open | Guest runtime is not established; collection membership cannot establish native states or N/A. |
| Windows round trips/process rejection/offline/Linux transfer | open | No live guest runtime/Windows or compatible pair tested. |
| Fixtures and live evidence per variant | automated-only | Three pinned variants and save/state refusals tested; title-specific guest fixtures and live evidence open. |

Sources: [pinned 8.3.1 manifest](../sources/es_systems-8.3.1.cfg),
[existing scope review rules](../../../engine/romm_sync_engine/retrobat_inventory.py),
[comparison collection generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/ExoDOS.Generator.cs).
