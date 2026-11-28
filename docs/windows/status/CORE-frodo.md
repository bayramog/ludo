# CORE-frodo / #57

**Mounted D64 persistence settled; media ownership/transfer remains unknown.**
Variant: `c64`. Dependencies #5/#13; #9/#12/#16/#145 reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/frodo.md)
and core information explicitly mark frontend states unsupported.
The second pass reviewed [the core](https://github.com/libretro/frodo-libretro/blob/891d20102a8894dd4fce73fb8bd2f623483fd05f/libretro/core/libretro.cpp)
and [the D64 image drive](https://github.com/libretro/frodo-libretro/blob/891d20102a8894dd4fce73fb8bd2f623483fd05f/Src/1541d64.cpp).
`ImageDrive::open_image` opens the mounted path in `r+b`, falling back to `rb`
and write protection. `write_sector` seeks/writes that same file: D64 progress
is in the mounted media, not an invented `<save root>/<stem>.srm`.
This does not establish which image a live GUI/subsystem session mounted, or
exclusive ownership of a multi-title disk. The shared policy explicitly
refuses whole-disk transfer; fixtures retain the mounted-media bytes.
T64/other media write behavior and actual runtime mapping remain open.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | C64 DLL/runtime and authoritative metadata unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Fixture rejects states and custom saves; disk-progress round trip remains open |
| Roots, overrides, region/member identity and containers | automated-only | Source establishes in-place mounted-D64 writes; shared media copying refused; live mounted-member identity and 8.3.1 config open |
| Real Windows/Linux transfers or incompatibility | open | No live disk/core/version pair |
| Authoritative native missing-feature proof | open | Frontend state absence documented; media persistence is unknown, not N/A |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows media saves, unrelated-file preservation and recovery remain open.
