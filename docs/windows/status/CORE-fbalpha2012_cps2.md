# CORE-fbalpha2012_cps2 / #48

**Implemented-automated for states; custom saves open.** Variant: `cps2`.
Dependencies #5/#13; existing #9/#12/#16/#145 contracts reused.

[Pinned CPS-2 documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/fbalpha2012_cps2.md)
and core information establish `FB Alpha 2012 CPS-2` and serialization.
`hiscore.dat` in `system/fbalpha2012` is a high-score definition file, not
exclusive title progress. Parent-family driver `.fs` evidence does not
establish every custom file in the shipped CPS-2 DLL.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | CPS-2 DLL/runtime hashes and `cps2` mapping unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | CPS-2 quick/1/42/auto and PNG fixtures; actual custom saves open |
| Roots, overrides, region/member identity and containers | automated-only | Source library sorting, exact member and config layers; custom/shared formats refused; 8.3.1 launch capture open |
| Real Windows/Linux transfers or incompatibility | open | No actual core/runtime pair or playable transfer |
| Authoritative native missing-feature proof | open | No battery/save feature marked N/A without DLL-specific evidence |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows round trips remain open; no settings/content migration.
