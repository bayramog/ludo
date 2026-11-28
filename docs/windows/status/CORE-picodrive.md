# CORE-picodrive / #113

Status: **implemented-automated, partial**. Variants: `gamegear`,
`mastersystem`, `megacd`, `megadrive`, `sega32x`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[PicoDrive docs](https://docs.libretro.com/library/picodrive/) document library
`PicoDrive`, cartridge `<content>.srm` and frontend states. Mega-CD backup RAM
and RAM-cart ownership are not established by that cartridge table; Mega-CD
battery discovery is refused rather than extending a cartridge rule silently.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Five manifest variants checked; installed hashes and live RomM mappings absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Four cartridge variants' `.srm`; all five quick/slot42/auto/PNG fixtures. Mega-CD persistence and native loading open. |
| Effective roots, overrides, region/member and containers | automated-only | All variant overrides/refusals tested; actual generated roots, disc-set/RAM-cart identity open. |
| Windows/Linux transfer or explicit incompatibility | open | No native core/version pair. |
| Native missing feature requires proof | open | No cartridge/system persistence inferred to be absent; Mega-CD is unverified, not N/A. |
