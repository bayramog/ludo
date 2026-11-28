# CORE-geolith / #66

**Implemented-automated for states and exclusive per-content NVRAM/cartridge RAM.**
Variant: `neogeo`. Dependencies #5/#13; #9/#12/#16/#145 reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/geolith.md)
documents serialization, `.nv`, `.mcr`, `.srm`, `.brm` and memory-card options.
The second pass located [pinned libretro source](https://github.com/libretro/geolith-libretro/blob/f91bfdee1e821c4078cea68187f72d7ee0f59d1b/libretro/libretro.c)
and [native save code](https://github.com/libretro/geolith-libretro/blob/f91bfdee1e821c4078cea68187f72d7ee0f59d1b/src/geo.c).
`geo_retro_gamename` strips the last extension from the content filename;
load/unload use `<frontend save directory>/<stem>.nv/.srm/.mcr/.brm`.
NVRAM is 64 KiB and applies to non-AES cartridge hardware; cartridge SRAM is
8 KiB and applies only when the cartridge has it. These two per-content files
are now opt-in opaque file contracts for resolved `.neo` content, not proof
of active hardware/options or live loading. The adapter refuses names/paths
that exceed the core's 128-byte basename / 292-byte destination buffers,
rather than guessing truncated names. Card containers still require a
format-aware adapter despite a per-content filename; CD `.brm` does not apply
to this cartridge-only manifest variant and remains refused.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | DLL/runtime, `.neo` member identity and `neogeo` metadata unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | `.nv`/`.srm` opaque bytes, backups and state/PNG slots covered; `.mcr`/CD `.brm` refused |
| Roots, overrides, region/member identity and containers | automated-only | Source-proven per-content native paths, `.neo` member/length guards and overrides covered; hardware/options and actual 8.3.1 roots open |
| Real Windows/Linux transfers or incompatibility | open | No live version/format pair |
| Authoritative native missing-feature proof | open | Source establishes mode-dependent saves; shipped DLL/options and card codec remain unverified, not native N/A |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows save/state transfers and unrelated-card preservation remain open.
