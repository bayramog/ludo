# EMU-flycast / #180

Status: **unknown; support remains open**. Variants: `atomiswave`, `dreamcast`,
`naomi2`, `naomi`, standalone flycast, no manifest core IDs. Dependencies:
#5, #16, #13; existing #9/#12/#145 contracts retained.
[Shared evidence](../runtime-save-evidence.md).

The pin contains arcade NVRAM resources, not ownership proof. Comparison
generator writes `Dreamcast.SavePath=<saves>/<system>/reicast`,
`SavestatePath=.../states` and `VMUPath=<saves>/<system>/flycast/vmu`.
It configures frontend state monitoring differently for arcade and Dreamcast
and synchronizes VMUs. Per-game VMU overrides, shared cards and arcade
NVRAM require actual effective config and native format-aware ownership.
Libretro Flycast docs are useful background but do not prove standalone paths.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | All four variants established; binary/version/hash, VMU/game/driver identity and server mapping unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | All variants refuse saves; no whole VMU or arcade/userdata copy. Existing Dreamcast helpers require native ownership evidence before reuse. |
| State slots/compression/version compatibility or native N/A | open | Arcade vs Dreamcast differences and frontend mirrors do not establish native slot/codec compatibility; no N/A claim. |
| Windows round trips/process rejection/offline/Linux transfer | open | No native Windows or compatible Linux transfer pair. |
| Fixtures and live evidence per variant | automated-only | All four variants and both refusals tested; VMU/NVRAM/native state and Windows evidence open. |

Sources: [8.3.1 resources](https://github.com/RetroBat-Official/retrobat/tree/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/flycast),
[comparison generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Flycast.Generator.cs),
[libretro background](https://docs.libretro.com/library/flycast/).
