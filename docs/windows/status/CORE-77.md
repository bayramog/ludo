# CORE-77 / #77: mame2000

**Partial; implemented-automated refusals, not Windows support.** Variant: `mame`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
MAME2000 docs declare states and mark frontend Saves absent. That does not
establish native NVRAM absence, filename ownership or driver compatibility.
No modern-MAME tree layout is imported into this core.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Actual 0.37b5 core build/hash, runtime and RomM mapping absent. |
| Battery, quick/numbered/auto states and thumbnails | open | NVRAM and driver-specific serialization remain unknown; no blanket state support or SRAM fallback. |
| Effective roots, overrides, region/member identity and containers | automated-only | Manifest variant layered-root/refusal fixture; native naming and effective 8.3.1 generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native round trips or evidenced binary pair. |
| Authoritative native absence before N/A | open | Frontend Saves marker is not proof that native persistent data is absent. |
