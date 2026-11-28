# CORE-fbalpha2012_cps3 / #49

**Implemented-automated for states; custom saves open.** Variant: `cps3`.
Dependencies #5/#13; existing #9/#12/#16/#145 contracts reused.

[Pinned CPS-3 documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/fbalpha2012_cps3.md)
and core information establish `FB Alpha 2012 CPS-3` and serialization.
Custom NVRAM/driver `.fs` handling must be tied to the actual binary and
driver identity; the adapter does not manufacture SRAM or copy whole roots.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | CPS-3 DLL/runtime and `cps3` metadata unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | CPS-3 state/PNG slot fixtures; driver saves and playable state loads open |
| Roots, overrides, region/member identity and containers | automated-only | Library sorting, exact member and config resolver; unknown custom/shared formats refused; actual 8.3.1 roots open |
| Real Windows/Linux transfers or incompatibility | open | No evidenced compatible version pair |
| Authoritative native missing-feature proof | open | No N/A inference from absent frontend battery evidence |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows round trips and recovery demonstrations remain open.
