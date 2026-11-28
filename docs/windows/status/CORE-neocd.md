# CORE-neocd / #103

Status: **implemented-automated, partial**. Variant: `neogeocd`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[NeoCD libretro docs](https://docs.libretro.com/library/neocd/) expose
`neocd_per_content_saves`, default Off, and library `NeoCD`.
Second-pass [pinned path implementation](https://github.com/libretro/neocd_libretro/blob/b1e04c738cb48a1dae0574b8877f6a116d270ca1/src/path.cpp)
settles the split: `On` uses `<frontend save directory>/<content stem>.srm`;
`Off` uses `<system directory>/neocd/neocd.srm`, a shared machine file.
[Option source](https://github.com/libretro/neocd_libretro/blob/b1e04c738cb48a1dae0574b8877f6a116d270ca1/src/libretro_variables.cpp)
defines exact `On`/`Off` values and requires restart.
[BackupRam](https://github.com/libretro/neocd_libretro/blob/b1e04c738cb48a1dae0574b8877f6a116d270ca1/src/libretro_backupram.cpp)
reads/writes that file; [libretro](https://github.com/libretro/neocd_libretro/blob/b1e04c738cb48a1dae0574b8877f6a116d270ca1/src/libretro.cpp)
also exposes backup RAM to the frontend and implements serialization.
Only explicitly captured `On` mode now returns `.srm`; shared/unknown modes
remain refused. Empty save-root fallback to system storage is deliberately not
synthesized. Installed versions and effective startup options still need capture.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest checked; installed core/hash and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Per-game `.srm`, quick/slot42/auto/PNG fixture round trips; native backup-RAM loading open. |
| Effective roots, overrides, region/member and containers | automated-only | Per-game override and shared/unknown battery refusal tested; exact generated launch config and restart-effective option capture open. |
| Windows/Linux transfer or explicit incompatibility | open | No native transfer or measured compatible version pair. |
| Native missing feature requires proof | open | Source establishes both modes; shared storage remains adapter-refused, not native unsupported. |
