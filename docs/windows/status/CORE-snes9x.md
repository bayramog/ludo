# CORE-snes9x / #125

**Implemented-automated; live acceptance remains open.**
Variants: `satellaview`, `snes`, `snes-msu1`, `sufami`.

[Pinned libretro documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/snes9x.md)
establishes `Snes9x`, frontend `.srm` and states, BS-X/Sufami firmware and
multi-cart loading. MSU-1 launches the `.sfc`; `.msu`/`.pcm` companions are
content, not saves. Every listed variant has a single-content fixture.
An MSU-1 fixture includes same-stem `.msu` and audio `.pcm` files: the
ownership scan does not mistake these nonlaunchable companions for another
game, and SRAM/state transport preserves their bytes without packing them.
Subsystem/multi-cart launches are explicitly refused until all members are
bound; BS-X special persistent data and dual Sufami banks are not guessed.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Four manifest rows pinned; native versions and SNES/Satellaview/Sufami RomM mappings unknown. MSU-1 is not silently collapsed into a RomM platform. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | `.srm` and quick/42/auto fixtures for all four single-content variants, plus paired PNG writer. Actual SRAM/native serialization and multi-cart banks remain open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Exact variant system root, core/directory/game overrides and exact member preserved. MSU assets never packed as saves; subsystem containers refused. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No binaries run; exact version/format pair and playable progress unproven. |
| Native missing features have authoritative proof, not invented N/A | open | Saves/states and multi-cart are native capabilities; missing multi-cart adapter is unimplemented, not N/A. |

[Shared evidence](../core-save-evidence.md) records generated-state-root
requirements, backup/rollback, fixtures and production wiring limitations.
