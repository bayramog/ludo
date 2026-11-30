# EMU-eden / #176

Status: **unknown; Windows support remains open**. Variant: `switch`, no core.
Dependencies: #5, #16, #13; existing #9/#12/#145 contracts retained.
[Shared evidence](../runtime-save-evidence.md).

The pinned portable template lives under `eden/user/config/qt-config.ini`.
`Data Storage` includes NAND/SD/save directory values and their `default` flags.
Comparison launcher overrides `Data%20Storage/save_directory` to the shared
`<saves>/switch/` tree. This is not necessarily the existing Linux Eden
`nand/user/save` layout. Accounts, device saves and title ownership must be
resolved from actual Windows configuration rather than scanning arbitrary NAND
for a title-shaped directory. Existing Linux discovery is left unchanged.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Variant and portable template established; generated paths/default flags, binary version/hash and account/title/server mapping unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | Explicit save refusal; no whole NAND/SD/account-root copying. Windows-owned title subtree adapter remains open. |
| State slots/compression/version compatibility or native N/A | open | No versioned proof of shipped Eden state availability/absence; no N/A assertion. |
| Windows round trips/process rejection/offline/Linux transfer | open | Existing Linux tests are not Windows round trips or a compatible OS/version pair. |
| Fixtures and live evidence per variant | automated-only | Exact switch/eden variant and both refusals tested; native configuration/account and Windows fixtures open. |

Sources: [8.3.1 portable template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/eden/user/config/qt-config.ini),
[comparison generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Eden.Generator.cs),
[existing Linux ownership](../../../engine/romm_sync_engine/emulator_saves.py).
