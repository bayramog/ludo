# CORE-frodo / #57

**Unknown disk-persistence layout; automated state/save refusal implemented.**
Variant: `c64`. Dependencies #5/#13; #9/#12/#16/#145 reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/frodo.md)
and core information explicitly mark frontend states unsupported.
They do not establish writable D64/T64/media persistence, redirect naming,
or ownership of multi-title disk images. Library `Frodo` is recorded, but
no generic SRAM file or whole-disk restore is inferred.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | C64 DLL/runtime and authoritative metadata unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Fixture rejects states and custom saves; disk-progress round trip remains open |
| Roots, overrides, region/member identity and containers | automated-only | Config resolver exists; shared/custom media copying refused; actual disk write path and 8.3.1 config open |
| Real Windows/Linux transfers or incompatibility | open | No live disk/core/version pair |
| Authoritative native missing-feature proof | open | Frontend state absence documented; media persistence is unknown, not N/A |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows media saves, unrelated-file preservation and recovery remain open.
