# CORE-b2 / #30

**Partial: unknown native acceptance; automated refusal implemented.**
Variant: `bbcmicro`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/b2_libretro.info)
reports `v0.1`, `savestate=false`, `libretro_saves=false`.
Its `savestate_features=serialized` does not override the explicit false flag.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/b2.md)
mark saves/states unsupported and describe content disk images, not a save root.
See [shared evidence](../retroarch-core-evidence.md) for existing capability/
adapter contracts and explicit refusal fixtures.

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Windows version and RomM mapping | open | Installed core/runtime and `bbcmicro` authoritative file/platform identity unknown. |
| Battery/states/thumbnails | automated-only | Variant explicitly refuses state/PNG and generic battery operations; no fabricated state round trip. |
| Effective roots, overrides, member and containers | automated-only | Shared resolver retained; unsupported state and shared disk/subsystem refusal tested. Native disk-write policy/config open. |
| Windows/Linux transfer evidence | open | No native data or tested runtime/core/version pair. |
| Native missing-feature proof | open | Source docs/metadata agree on no saves/states; confirm installed binary before N/A, and separately establish disk writeback behavior. |
