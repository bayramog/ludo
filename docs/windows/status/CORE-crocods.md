# CORE-crocods / #37

**Partial: implemented-automated; live Windows acceptance open.**
Variant: `amstradcpc`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/crocods_libretro.info)
reports `v1`, states true, libretro saves false.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/crocods.md)
identify internal name `crocods` and frontend `'content-name'.state#` files.
Disk writeback/battery support is not established by the false libretro flag.
See [shared source/config/fixture evidence](../retroarch-core-evidence.md).

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Windows versions and RomM mapping | open | Installed DLL/runtime and authoritative CPC platform/file identity unknown. |
| Battery/states/thumbnails | automated-only | Quick/zero/42/auto/PNG fixture; unknown battery/media storage explicitly refused. |
| Roots, overrides, member and containers | automated-only | Explicit effective configs/member and shared disk/subsystem refusal; native writeback/config open. |
| Windows/Linux transfers | open | No native progress/load or compatible core/version/OS pair. |
| Missing native-feature proof | open | No generic SRAM metadata is not proof of no writable CPC media. |
