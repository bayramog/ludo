# CORE-bsnes / #33

**Partial: implemented-automated; live Windows acceptance open.**
Variants: `gb`, `sgb-msu1`, `snes`, `snes-msu1`, `sufami`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/bsnes_libretro.info)
reports `115`, states/saves true and subsystem support.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/bsnes.md)
document per-content `.srm`, `.rtc`, `.psr` and frontend `.state#`.
The fork's own
[pinned storage source](https://github.com/libretro/bsnes-libretro/blob/f9344df74b3a6de49996cd4841038443ef595502/bsnes/target-libretro/program.cpp#L484-L650)
independently confirms `.srm`/`.rtc` naming in both SNES and Game Boy handlers
under the effective frontend save root.
The table admits `.srm`/`.rtc` for single-content `gb`, `snes`, `snes-msu1`
only. SGB/Sufami member/subsystem ownership is not inferred: all artifacts for
`sgb-msu1` and `sufami` are now refused even if the caller claims exclusive
non-subsystem ownership. `.psr` is documented Satellaview data, not an included
manifest variant, and is not admitted by this batch. Source metadata warns
against importing compressed saves; no conversion/compatibility is claimed.
See [shared evidence](../retroarch-core-evidence.md) for paths, contracts and recovery.

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Pin Windows versions and RomM mappings | open | Source version only; Windows DLL/runtime and all five RomM identities unverified. |
| Battery/states/thumbnails | automated-only | All variants cover state/PNG names or unresolved-subsystem refusal; three single-content variants additionally round-trip `.srm`/`.rtc` envelopes with backups. Native loads open. |
| Roots, overrides, region/member, containers | automated-only | Effective config and exact content identity; SGB/Sufami subsystem/shared save sets refused. MSU data/member and cartridge/RTC/native codec validation open. |
| Windows/Linux transfers | open | No evidenced runtime/core/version/content/OS pair or compressed-save import test. |
| Native missing-feature proof | open | Native save support exists; unmapped SGB/Sufami storage is not N/A. |
