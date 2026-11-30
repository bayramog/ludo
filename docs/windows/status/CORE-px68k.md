# CORE-px68k / #119

Status: **implemented-automated, partial**. Variant: `x68000`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[PX68k docs](https://docs.libretro.com/library/px68k/) report no frontend
Saves/States and document `<system>/keropi/config` and `keropi/sram.dat`.
That SRAM is machine-level storage, not a ROM-stem save.
Second-pass [pinned libretro source](https://github.com/libretro/px68k-libretro/blob/e94595f2bdd63da2b9fafef96f53f151746b1544/libretro.c)
contradicts the stale state table: `retro_serialize_size`, `retro_serialize`
and `retro_unserialize` implement PX68KSS save/load, with library `PX68K`.
The resolver now returns frontend quick/numbered/auto/PNG candidates.
[SRAM source](https://github.com/libretro/px68k-libretro/blob/e94595f2bdd63da2b9fafef96f53f151746b1544/x68k/sram.c)
still uses the global `sram.dat`; that file and mutable disks remain refused.
Neither this current source pin nor fixtures prove RetroBat's installed binary
or native loading/cross-version compatibility.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest fixture checked; installed version/hash and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Quick/slot42/auto/PNG fixture round trips; shared battery refused; no native round trip claimed. |
| Effective roots, overrides, region/member and containers | automated-only | Global SRAM/disk fallback prohibited; refusal fixture covers the variant. Native actual roots open. |
| Windows/Linux transfer or explicit incompatibility | open | No native version pair or format-aware disk transfer. |
| Native missing feature requires proof | open | Current source implements states; stale docs cannot justify native N/A. |
