# CORE-geolith / #66

**Implemented-automated for state names; native saves/cards unknown.**
Variant: `neogeo`. Dependencies #5/#13; #9/#12/#16/#145 reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/geolith.md)
documents serialization, `.nv`, `.mcr`, `.srm`, `.brm` and memory-card enable/
write-protection options. This directory list does not establish exact
content-versus-global filename derivation or per-game ownership for every
mode/version. The precise current core source path was not established in this
research pass; no guessed raw NVRAM/card/BRAM codec or whole-root restore is used.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | DLL/runtime, `.neo` member identity and `neogeo` metadata unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | State/PNG slots covered; native `.nv`/`.mcr`/`.srm`/`.brm` saves explicitly refused pending ownership/source proof |
| Roots, overrides, region/member identity and containers | automated-only | Config/member/library seam; shared/custom storage refusal; actual 8.3.1 roots/options and filenames open |
| Real Windows/Linux transfers or incompatibility | open | No live version/format pair |
| Authoritative native missing-feature proof | open | Saves/cards are documented; missing source/codec evidence is not native N/A |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows save/state transfers and unrelated-card preservation remain open.
