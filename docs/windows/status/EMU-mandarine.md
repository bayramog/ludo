# EMU-mandarine / #196

**unknown; title/account-aware save/state implementation remains open.**
Variant: `3ds`. Dependencies reviewed: #5, #16, #13.

The researched generator edits `user/config/qt-config.ini` and enables custom
storage through `[Data%20Storage] use_custom_storage` and its `\default`
flag. It proposes `saves/3ds/mandarine/nand` and
`saves/3ds/mandarine/sdmc` through `nand_directory` and `sdmc_directory`
with corresponding default flags disabled.

Neither whole NAND nor SDMC root is an exclusive title save. Existing shared
3DS folder adapters require actual title/account/component identity; they
cannot be pointed at the entire Mandarine storage root. The source does not
establish this installed fork's title mapping, native states or compatible
version pair. No Citra/other 3DS capability is inherited by name.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping | open | Config/storage research only; actual fork binary/version, title/account identity and server mapping unverified. |
| Per-game discover/upload/restore without shared-data loss | open | NAND/SDMC require evidenced title/component extraction; explicit unknown refusal, never whole-root copying. |
| State slots, compression, version compatibility / N/A | open | Fork-specific native state location/format/version evidence missing; no N/A inference. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No runtime/device/account evidence. |
| Per-variant fixtures and live evidence | automated-only | `3ds/mandarine` unknown refusal preserves unrelated storage; live open. |

Sources: [pinned inventory](../sources/README.md),
[researched Mandarine generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/Mandarine.Generator.cs),
[existing format-aware directory adapters](../../../engine/romm_sync_engine/folder_saves.py).
See [batch evidence](../native-save-evidence.md) for source-release uncertainty
and full-suite results. Adapter availability is not native title evidence.
