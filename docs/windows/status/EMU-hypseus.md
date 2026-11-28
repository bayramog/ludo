# EMU-hypseus / #186

Status: **unknown; support remains open**. Variants: `actionmax`, `daphne`,
`singe`, core `hypseus` for each. Dependencies: #5, #16, #13; existing
#9/#12/#145 contracts retained. [Shared evidence](../runtime-save-evidence.md).

8.3.1 includes Hypseus input configuration, not a uniform save contract.
Comparison shared Daphne/Hypseus generator has distinct Action Max, Daphne,
Singe script and ZIP launch paths. Daphne-style board NVRAM and script-defined
Singe files need different ownership evidence. Singe inventory is review-needed:
verify hardware-emulation titles and exclude native/source-port execution.
No per-shortcut save filename or shared directory ownership is inferred.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | All three exact core variants recorded; binary/version/hash, board/script/content and server identity unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | All save variants refuse; no whole game/script/userdata trees or unknown shared containers copied. Native NVRAM/script adapters open. |
| State slots/compression/version compatibility or native N/A | open | No versioned shipped Hypseus proof of state support/absence per mode; no N/A claim. |
| Windows round trips/process rejection/offline/Linux transfer | open | No Windows/native runtime or compatible pair tested. |
| Fixtures and live evidence per variant | automated-only | All three pinned core selections and save/state refusals tested; native per-mode and Windows fixtures open. |

Sources: [8.3.1 Hypseus template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/hypseus/hypinput.ini),
[comparison shared generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Daphne.Generator.cs),
[pinned inventory](../sources/es_systems-8.3.1.cfg).
