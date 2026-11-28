# CORE-emuscv / #43

**Partial: implemented-automated; live Windows acceptance open.** Variant: `scv`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/emuscv_libretro.info)
reports `0.15`, states true, libretro saves false. Its notes explicitly
identify `.cart` files appearing in the save directory as converted cartridge
content, **not gameplay saves**, and multi-part `.0`/`.1`/`.2`/`.3` ROMs.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/emuscv.md)
were checked; no exclusive battery format established. A generated cartridge
or multipart group is not admitted by the save table.
See [shared evidence/contracts](../retroarch-core-evidence.md).

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Windows versions and RomM mapping | open | Installed DLL/runtime and SCV ROM/multipart identity unknown. |
| Battery/states/thumbnails | automated-only | Quick/zero/42/auto/PNG contract for an explicitly exclusive member; unknown battery and `.cart` as save explicitly refused. |
| Roots, overrides, member and containers | automated-only | Effective generated config/exact member and shared/subsystem refusal; native multipart/cartridge conversion mapping open. |
| Windows/Linux transfer evidence | open | No native state load or evidenced compatible version/content/OS pair. |
| Missing native-feature proof | open | False libretro save metadata is not sufficient native save proof for the installed binary. |
