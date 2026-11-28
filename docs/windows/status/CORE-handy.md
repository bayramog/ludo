# CORE-handy / #69

**Implemented-automated for states; frontend battery unsupported at research revision.**
Variant: `lynx`. Dependencies #5/#13; #9/#12/#16/#145 reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/handy.md)
and core information establish `Handy`, frontend state serialization and no
frontend saves. The adapter resolves `<content stem>.state`, numbered/auto
variants and associated PNG names; it does not manufacture `.srm`/RTC files.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | Lynx DLL/runtime, firmware and metadata mapping unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | State/PNG slot fixtures and opaque-byte restore; battery refused; actual load/resume open |
| Roots, overrides, region/member identity and containers | automated-only | Library/config/member seam; custom/shared formats refused; real generated 8.3.1 roots open |
| Real Windows/Linux transfers or incompatibility | open | No live version/OS pair; serialization metadata is not portable-layout proof |
| Authoritative native missing-feature proof | open | Documented frontend-save absence needs shipped-DLL confirmation before N/A closure |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows state round trips and recovery remain open; no shell changes.
