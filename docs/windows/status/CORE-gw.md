# CORE-gw / #68

**Automated native-feature refusal; no save/state support claim.**
Variants: `gw`, `lcdgames`. Dependencies #5/#13; #9/#12/#16/#145 reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/gw.md)
and core information explicitly mark frontend saves and states unsupported,
library `GW`. The manifest's two hardware-system entries are retained as
inventory; no fabricated `.srm`, state, clock or score container is created.
This does not admit unrelated native games or fantasy-console runtimes.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | Actual DLL/runtime and both system/content mappings unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Both fixtures explicitly refuse unsupported frontend saves/states; actual binary confirmation open |
| Roots, overrides, region/member identity and containers | automated-only | Generic storage refused; existing resolver remains unchanged; generated 8.3.1 roots and native score persistence unverified |
| Real Windows/Linux transfers or incompatibility | open | No live pair; missing frontend feature does not establish all native storage absence |
| Authoritative native missing-feature proof | open | Source metadata/docs provide feature evidence, but shipped DLL must be pinned before issue-level native N/A closure |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows acceptance remains open; no whole-container copying.
