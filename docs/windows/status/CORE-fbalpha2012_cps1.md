# CORE-fbalpha2012_cps1 / #47

**Implemented-automated for states; custom saves open.** Variant: `cps1`.
Dependencies #5/#13; existing #9/#12/#16/#145 contracts reused.

[Pinned CPS-1 documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/fbalpha2012_cps1.md)
and core information establish `FB Alpha 2012 CPS-1` and serialization.
High-score support uses `hiscore.dat` in `system/fbalpha2012`; this configuration
data is not a per-game battery save. The parent source's driver `.fs` layout
is not enough to claim a complete CPS-1 DLL-specific save codec.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | Installed CPS-1 DLL/runtime and `cps1` metadata unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | CPS-1 slot/PNG fixtures; custom save/high-score round trips open |
| Roots, overrides, region/member identity and containers | automated-only | Library-name sorting and exact-member config seam; unestablished custom/shared files refused; generated 8.3.1 config open |
| Real Windows/Linux transfers or incompatibility | open | No actual runtime/version pair |
| Authoritative native missing-feature proof | open | No N/A claim; frontend/custom persistence must be distinguished in the shipped binary |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows load/resume, backup and cross-OS transfers remain open.
