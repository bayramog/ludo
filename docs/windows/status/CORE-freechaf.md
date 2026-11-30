# CORE-freechaf / #54

**Implemented-automated for states; no frontend battery contract.**
Variant: `channelf`. Dependencies #5/#13; #9/#12/#16/#145 reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/freechaf.md)
does not enumerate state/battery capabilities. The
[reviewed core source](core-b2-evidence.md) establishes serialization and
`FreeChaF`; SAVE_RAM/RTC cases are commented out and return no save memory.
The table therefore permits state files but refuses fabricated `.srm`.
In-memory RAM/custom devices are not treated as persistent battery storage.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | Shipped DLL/runtime and `channelf` mapping unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Channel F state/PNG slots covered; frontend battery refused using source evidence; actual state load open |
| Roots, overrides, region/member identity and containers | automated-only | `FreeChaF` library sorting and exact-member config resolver; shared/custom formats refused; 8.3.1 generated roots open |
| Real Windows/Linux transfers or incompatibility | open | Serialization of native structures does not prove cross-OS layout compatibility |
| Authoritative native missing-feature proof | open | Research source shows no frontend SAVE_RAM/RTC; installed DLL proof needed before native N/A acceptance |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows round trips remain open; no inferred clock/save feature.
