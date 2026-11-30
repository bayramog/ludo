# CORE-77 / #77: mame2000

**Partial; implemented-automated refusals, not Windows support.** Variant: `mame`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Source at `181b42e5da0d2f0c7a2e59244f23633ed594de2e` contradicts the docs'
state checkmark: `retro_serialize_size` returns zero, serialize/unserialize
return false, and frontend battery memory is absent. Explicit state refusal
now records that source boundary. Native persistence is NOT absent:
`SAVEDIR/mame2000/nvram/<driver>.nv` is opened using the selected driver,
while memcards use their own filenames under `mame2000/memcard`.
Driver-shared files remain refused, not treated as content SRAM.
[Source details](../core-b3-evidence.md#second-pass-source-findings).

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Actual 0.37b5 core build/hash, runtime and RomM mapping absent. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | All four frontend state slots refuse source-declared unsupported serialization; SRAM refusal distinguishes missing frontend memory from native NVRAM. |
| Effective roots, overrides, region/member identity and containers | automated-only | Variant root/refusal fixture; source establishes driver-named native NVRAM, which is not authorized for raw restore. Actual 8.3.1 generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native round trips or evidenced binary pair. |
| Authoritative native absence before N/A | done-with-evidence | Pinned source proves frontend serialization/battery-memory absence only. Installed Windows binary identity remains open; native NVRAM exists, so the issue is not closed as N/A. |
