# CORE-prosystem / #117

Status: **implemented-automated, partial**. Variant: `atari7800`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[ProSystem docs](https://docs.libretro.com/library/prosystem/) document
`ProSystem`, no frontend Saves and `<content>.state#`. Battery discovery is
explicitly refused; unsupported cartridge peripherals/persistence are not
invented from this table.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest checked; installed hashes and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Quick/slot42/auto/PNG fixtures and battery refusal; native state loading open. |
| Effective roots, overrides, region/member and containers | automated-only | Variant override and exact member tested; actual generated RetroBat roots open. |
| Windows/Linux transfer or explicit incompatibility | open | No runtime/core pair executed. |
| Native missing feature requires proof | open | Docs' absent frontend Saves is not installed-version N/A closure. |
