# CORE-freeintv / #55

**Implemented-automated for states; frontend battery unsupported at research revision.**
Variant: `intellivision`. Dependencies #5/#13; #9/#12/#16/#145 reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/freeintv.md)
states saves unsupported and states supported, library `FreeIntv`.
No SRAM/RTC file is invented; game progress is represented only by the
researched frontend state-file contract.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | Intellivision DLL/runtime, firmware and RomM mapping unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | State/PNG slots covered; generic battery refused; native load and thumbnail generation open |
| Roots, overrides, region/member identity and containers | automated-only | Config resolver/source library/exact member; unknown/shared formats refused; real 8.3.1 roots still required |
| Real Windows/Linux transfers or incompatibility | open | No live core/version pair |
| Authoritative native missing-feature proof | open | Documented frontend-save absence is source evidence; actual DLL must be pinned before native N/A closure |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows state round trips and recovery demonstrations remain open.
