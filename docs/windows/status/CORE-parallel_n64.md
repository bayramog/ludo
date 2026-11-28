# CORE-parallel_n64 / #109

Status: **implemented-automated, partial**. Variants: `n64`, `n64dd`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[ParaLLEl N64 docs](https://docs.libretro.com/library/parallel_n64/) document
library `ParaLLEl N64` and states, but the inspected directory section does
not establish battery members/naming or N64DD writable disk ownership.
Battery discovery for both variants is refused rather than copying another
N64 core's format by analogy.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Both manifest variants checked; installed hashes and live RomM mappings absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Both variants' quick/slot42/auto/PNG fixtures; battery layout and native state loading open. |
| Effective roots, overrides, region/member and containers | automated-only | Both override folders/refusals tested; generated roots, disk/Transfer Pak storage open. |
| Windows/Linux transfer or explicit incompatibility | open | No native transfer or compatible version pair. |
| Native missing feature requires proof | open | Battery uncertainty is not native unsupported or N/A. |
