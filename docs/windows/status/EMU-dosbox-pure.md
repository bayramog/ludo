# EMU-dosbox-pure / #173

Status: **unknown; support remains open**. Variant: `dos`, standalone
`dosbox-pure`, no manifest core. Dependencies: #5, #16, #13; existing
#9/#12/#145 contracts retained. [Shared evidence](../runtime-save-evidence.md).

This is not `libretro/dosbox_pure`. The pinned standalone `DOSBoxPure.cfg`
does not establish save ownership. Comparison generator writes JSON
`path_saves=<saves>/dos/dosbox-pure`, explicitly noting support since **1.0
Preview 6**, and migrates the emulator's old `saves` directory. That version
must not be assumed shipped with RetroBat 8.3.1. Libretro docs describe ZIP,
directories and HDD images plus frontend saves/states, not the standalone
container layout or an exclusive per-game ownership contract.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Standalone variant established; Preview version, effective JSON/launch content and server mapping unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | Save refusal prevents ZIP/HDD/container copying and unsafe whole-folder migration. Proven exclusive delta/save extraction remains open. |
| State slots/compression/version compatibility or native N/A | open | Libretro states exist but do not prove standalone paths/slots/codecs; no N/A claim. |
| Windows round trips/process rejection/offline/Linux transfer | open | No native runtime or compatible pair tested. |
| Fixtures and live evidence per variant | automated-only | Pinned standalone variant/refusals and wrong-libretro selection rejection tested; native-layout/live evidence open. |

Sources: [8.3.1 standalone template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/dosbox-pure/DOSBoxPure.cfg),
[comparison generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/DosBoxPure.Generator.cs),
[libretro documentation](https://docs.libretro.com/library/dosbox_pure/).
