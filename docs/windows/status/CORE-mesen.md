# CORE-mesen / #98

Status: **implemented-automated, partial**. Variants: `fds`, `nes`.
Dependencies: #5, #13; reuse #9/#12/#16/#145 as described in
[shared evidence](core-b4-evidence.md), including verification and recovery boundaries.

[Mesen libretro docs](https://docs.libretro.com/library/mesen/) document library
`Mesen`, cartridge `<content>.srm` and frontend states. They do not establish
FDS disk-write/patch ownership; the adapter refuses FDS battery discovery rather
than treating a cartridge SRAM rule as FDS evidence.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest variants are fixture-checked; no binary/hash or live RomM platform/file mapping. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | NES `.srm`; both variants' `.state`, `.state42`, `.state.auto`/PNG paths and synthetic round trips. FDS battery format remains open. |
| Effective roots, overrides, region/member and containers | automated-only | Exact member and game overrides tested for both variants; FDS disk layout and actual RetroBat-generated roots open. |
| Windows/Linux transfer or explicit incompatibility | open | Neither runtime executed; no compatible version pair. |
| Native missing feature requires proof | open | FDS uncertainty is not N/A; installed-version native behavior must be evidenced. |
