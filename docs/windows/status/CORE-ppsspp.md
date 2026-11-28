# CORE-ppsspp / #116

Status: **implemented-automated, partial**. Variant: `psp`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[PPSSPP libretro docs](https://docs.libretro.com/library/ppsspp/) document
library `PPSSPP`, saves in `<save directory>/PSP/SAVEDATA` and frontend states.
`PSP/PPSSPP_STATE` is described as an obsolete state location. The whole PSP
tree includes other games, DLC, fonts, cheats and caches; it is never packed.
Save-folder identity needs native game-ID/slot mapping before using F3's
existing owned-directory adapter.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest checked; installed hashes, PSP game-ID and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Frontend quick/slot42/auto/PNG fixtures; SAVEDATA discovery refused pending exact ownership. Native state/save load open. |
| Effective roots, overrides, region/member and containers | automated-only | Variant override/refusal tested; effective memstick location, save-directory ownership and generated roots open. |
| Windows/Linux transfer or explicit incompatibility | open | No native transfer or version pair. |
| Native missing feature requires proof | open | Native SAVEDATA exists; missing mapping is not N/A. |
