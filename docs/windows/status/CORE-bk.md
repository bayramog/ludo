# CORE-bk / #31

**Partial: unknown; automated refusal of malformed evidence implemented.**
Variant: `bk`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/bk_libretro.info)
reports `1.00`, `savestate="serialized"` (not a boolean),
`libretro_saves=false`, and subsystem support.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/bk.md)
were checked, but metadata/source/binary state availability was not reconciled.
The implementation does not coerce the nonempty string to supported.
See [shared evidence](../retroarch-core-evidence.md) for reused contracts/fixtures.

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Pin Windows versions and RomM mapping | open | Installed binary/runtime and authoritative BK RomM identity unknown. |
| Battery/states/thumbnails | automated-only | Variant rejects malformed state evidence and unknown battery; no support or native N/A claim. |
| Roots, overrides, member and containers | automated-only | Exact-member and shared/subsystem refusal fixtures; disk/subsystem memory names and native config open. |
| Windows/Linux transfers | open | No native load or evidenced compatible OS/version pair. |
| Native missing-feature proof | open | Invalid state flag cannot prove either support or lack of states; save/disk capability requires native/source reconciliation. |
