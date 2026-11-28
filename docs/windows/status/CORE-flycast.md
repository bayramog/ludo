# CORE-flycast / #53

**Implemented-automated for state files; VMU/arcade persistence open.**
Variants: `atomiswave`, `dreamcast`, `naomi`, `naomi2`.
Dependencies #5/#13; existing #9/#12/#16/#145 seams reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/flycast.md)
documents serialization and `flycast_per_content_vmus`: disabled uses shared
`system/dc/vmu_save_A1.bin` (and B1/C1/D1); per-content modes use SAVE_DIRECTORY.
Existing `sync_core` VMU discovery also accounts for eight ports and disc-header
IDs, reflecting version-dependent behavior beyond the simplified docs.
The shipped core/version/options and exact disc/driver identity must decide
the effective filenames. No generic VMU, flash/NVRAM or arcade EEPROM copying
is enabled; use the existing game-aware VMU codec only with proven ownership.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | Four system mappings, actual DLL/runtime hashes and BIOS/options unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | All four variants exercise frontend state slots/PNGs; VMU and arcade persistent-file round trips open |
| Roots, overrides, region/member identity and containers | automated-only | Exact member/config resolver; shared/custom storage explicitly refused; actual system/save roots and VMU migration/options open |
| Real Windows/Linux transfers or incompatibility | open | No live version/renderer pair; VMU codec availability is not Windows evidence |
| Authoritative native missing-feature proof | open | No N/A claim for VMUs or arcade saves; unresolved layouts remain open |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows load/resume and preservation of other games on VMUs remain open.
