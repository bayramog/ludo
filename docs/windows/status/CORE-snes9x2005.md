# CORE-snes9x2005 / #126

**Implemented-automated; live acceptance remains open.** Variant: `snes`.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/snes9x_2005.md)
establishes library `Snes9x 2005`, frontend `<content>.srm` and serialized
states. Its save/state folder is resolved independently from `Snes9x`; no
cross-core state compatibility is inferred from the SNES platform.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Pinned `snes/libretro/snes9x2005` inventory; no installed hashes or RomM SNES ID. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | SRAM and quick/42/auto fixtures; paired-thumbnail failure recovery uses F3-02. Actual in-core loads and PNG transport remain open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Generated roots, actual library-name override directories and exact content member tested. Unknown archive/subsystem ownership refused. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No core pair tested; envelope rejects core/version/OS differences without a migration or compatibility policy. |
| Native missing features have authoritative proof, not invented N/A | open | Documented native SRAM/state features remain unverified for bundled binaries; none closed as N/A. |

[Shared evidence](../core-save-evidence.md) supplies source boundaries,
fixtures, backups/rollback, verification and the opt-in-only runtime seam.
