# CORE-puae / #118

Status: **implemented-automated, partial**. Variants: `amiga1200`, `amiga4000`,
`amiga500`, `amigacd32`, `amigacdtv`. Dependencies: #5, #13.
See [shared evidence](core-b4-evidence.md).

[PUAE docs](https://docs.libretro.com/library/puae/) document CD32/CDTV
`<content>.nvr`, states and `BootHD`, `WHDLoad`, `WHDSaves` directories/HDFs.
[Pinned source](https://github.com/libretro/libretro-uae/blob/d366f77c60e5a5f059f129cc3773d3048306083b/libretro/libretro-core.c)
sets library `PUAE`, unlike the docs' lowercase internal-name description.
The table uses the source name. Second-pass review found that
`puae_shared_nvram = enabled` selects `puae.nvr` (CD32) or `puae_cdtv.nvr`
(CDTV) instead of a title file; no-content startup also uses shared storage.
Only **explicitly captured `disabled`** with identified content returns
CD32/CDTV `<content stem>.nvr`. Shared/unknown modes, shared HDFs and writable
floppy/HDD content are refused, not zipped wholesale. The option is
restart-effective; these paths do not prove an installed model/configuration.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Five manifest variants checked; actual library/hash and live RomM mappings absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | CD32/CDTV `.nvr`; all five quick/slot42/auto/PNG fixtures. Other writable media and native loading open. |
| Effective roots, overrides, region/member and containers | automated-only | Both NVRAM modes/unknown refusal and source-named `PUAE` overrides tested; actual generated roots, multi-disk/HDF ownership open. |
| Windows/Linux transfer or explicit incompatibility | open | No native version pair or disk/NVRAM transfer. |
| Native missing feature requires proof | open | HDF/floppy persistence is unimplemented here, not native N/A. |
