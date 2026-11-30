# EMU-dolphin-triforce / #171

Status: **unknown; support remains open**. Variant: `triforce`, no core.
Dependencies: #5, #16, #13; existing #9/#12/#145 contracts retained.
[Shared evidence](../runtime-save-evidence.md).

8.3.1 supplies a separate dolphin-triforce `User/Config/Dolphin.ini` and
Triforce resources. Comparison shared Dolphin generator selects this executable
root and gates ordinary Dolphin storage rewrites on `!_triforce`. Reusing the
GameCube/Wii paths or ordinary Dolphin savestates would therefore be unsafe.
Actual Triforce card/NVRAM ownership, title IDs and state format remain unknown.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Dedicated template/root evidenced; shipped binary/hash, generated config and title/server mapping unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | Explicit save refusal; never copy entire User/Triforce trees or unknown card images. Format-aware ownership remains open. |
| State slots/compression/version compatibility or native N/A | open | No native state/version proof for the shipped fork; ordinary Dolphin state support is not inherited. |
| Windows round trips/process rejection/offline/Linux transfer | open | No Windows/native round trips or compatible version pair. |
| Fixtures and live evidence per variant | automated-only | Exact pinned variant and save/state refusals tested; native-layout and live evidence remain open. |

Sources: [8.3.1 fork template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/dolphin-triforce/User/Config/Dolphin.ini),
[comparison shared generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Dolphin.Generator.cs),
[pinned inventory](../sources/es_systems-8.3.1.cfg).
