# CORE-amiberry / #24

**Partial: implemented-automated; live Windows acceptance open.**
Variants: `amiga1200`, `amiga4000`, `amiga500`, `amigacd32`, `amigacdtv`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/amiberry_libretro.info)
reports `v8.3.0`, `savestate=true`, no save metadata.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/amiberry.md)
identify library `Amiberry`. Comparison launcher source uses
`<configured saves>/<system>/LR-amiberry`; its membership in RetroBat 8.3.1
is unproven, so [shared evidence](../retroarch-core-evidence.md) requires the
actual generated config instead. No standalone `.uss` convention is assumed.

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Windows versions and RomM mappings | open | Source metadata only; all five installed runtime/RomM identities unverified. |
| Battery/states/thumbnails | automated-only | All five state-slot/PNG fixtures; writable floppy/HDF/CD-related formats unknown, not `.srm`. |
| Roots, overrides, region/member, containers | automated-only | Explicit effective configs/member identity and shared-storage/subsystem refusal for every variant. HDF/WHDLoad ownership and native config open. |
| Windows/Linux transfer evidence | open | No live progress/load or tested core/options/version pair. |
| Missing native-feature proof | open | No battery metadata is not proof that Amiga disks/HDDs cannot save. |
