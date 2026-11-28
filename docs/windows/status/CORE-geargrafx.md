# CORE-geargrafx / #61

**Implemented-automated for frontend SRAM/states; shared MB128 unsupported.**
Variant: `supergrafx`. Dependencies #5/#13; #9/#12/#16/#145 reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/geargrafx.md)
documents `<content stem>.srm`, states and shared `geargrafx_mb128.sav`
when Memory Base 128 is enabled. Content/device-dependent SRAM presence is not
inferred from the system name. MB128 is not an exclusive title file and has
no generic restore fallback; an actual format-aware adapter is required.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | DLL/runtime, device options and `supergrafx` mapping unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Synthetic SRAM backup/restore and state/PNG slots; native content/device persistence open |
| Roots, overrides, region/member identity and containers | automated-only | Library-name sorting/exact member/config seam; shared MB128 and unknown containers refused; actual 8.3.1 config open |
| Real Windows/Linux transfers or incompatibility | open | No live version/device pair |
| Authoritative native missing-feature proof | open | No missing SRAM/MB128 feature claimed N/A |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows round trips and unrelated MB128 data preservation remain open.
