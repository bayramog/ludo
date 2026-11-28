# CORE-fuse / #58

**Implemented-automated for Spectrum states; ZX81 remains unknown.**
Variants: `zx81`, `zxspectrum`. Dependencies #5/#13; #9/#12/#16/#145 reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/fuse.md)
documents Spectrum machines, no frontend saves, and `.state#` files.
The 8.3.1 manifest also assigns Fuse to `zx81`; that inventory entry does not
prove native ZX81 emulation or a compatible state format. The table returns
unknown for ZX81 states rather than substituting the `81` core.
Writable tape/disk/media containers have no generic copy contract.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | DLL/runtime, both metadata mappings and ZX81 runtime selection unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Spectrum state/PNG slots covered; ZX81 unknown and generic saves refused |
| Roots, overrides, region/member identity and containers | automated-only | `Fuse` library and exact-member config seam; tape/disk/shared storage refused; actual 8.3.1 generated config open |
| Real Windows/Linux transfers or incompatibility | open | No live version/machine/firmware pair |
| Authoritative native missing-feature proof | open | Spectrum frontend-save absence documented; ZX81 mismatch is unknown, not native N/A |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows Spectrum round trips and ZX81 manifest/runtime reconciliation remain open.
