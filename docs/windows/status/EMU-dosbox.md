# EMU-dosbox / #172

Status: **unknown; support remains open**. Variant: `dos`, no core.
Dependencies: #5, #16, #13; existing #9/#12/#145 contracts retained.
[Shared evidence](../runtime-save-evidence.md).

The pinned manifest selects a standalone DOSBox runtime, not a libretro core.
Comparison generator consumes title-specific DOSBox configuration/commands.
Guest saves can be anywhere in mounted host folders or disk images, not
necessarily a file named after the launch shortcut. A whole mounted directory
or HDD backup cannot safely represent one game.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Exact DOS variant established; shipped DOSBox fork/version, mount graph, guest identity and server mapping unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | Explicit save refusal; mounted trees/images are never treated as exclusive files. Title-specific extraction remains open. |
| State slots/compression/version compatibility or native N/A | open | No versioned shipped-fork proof of states or their absence; generic DOSBox expectations are insufficient for N/A. |
| Windows round trips/process rejection/offline/Linux transfer | open | No native execution or compatible OS/version pair. |
| Fixtures and live evidence per variant | automated-only | Pinned variant and save/state refusals covered; guest-layout and Windows evidence open. |

Sources: [8.3.1 DOSBox templates](https://github.com/RetroBat-Official/retrobat/tree/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/dosbox),
[comparison generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/DosBox.Generator.cs),
[pinned inventory](../sources/es_systems-8.3.1.cfg).
