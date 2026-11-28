# CORE-nestopia / #104

Status: **implemented-automated, partial**. Variants: `fds`, `nes`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[Nestopia docs](https://docs.libretro.com/library/nestopia/) and
[pinned source](https://github.com/libretro/nestopia/blob/349bc90ce4963b73120104590b3d6d893c9df8ce/libretro/libretro.cpp)
establish `Nestopia`, NES `<content>.srm` and FDS
`nestopia_fds_savefile_format`: `sav_ups` selects **only `.sav` containing UPS
patch bytes**, `ups`
selects `.ups`, `ips` selects `.ips`. Missing/unknown effective options are
refused, not defaulted or converted. Docs warn that changing formats can
overwrite/delete saves; this batch does not perform that migration. The second
pass corrected the erroneous extra `.ups` candidate: source chooses exactly
one extension in the file callback, independently from the patch encoding.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Both manifest variants checked; installed hashes and live RomM mappings absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | NES SRAM and all three FDS naming modes; both variants' quick/slot42/auto/PNG fixture restoration. Native patch loading open. |
| Effective roots, overrides, region/member and containers | automated-only | Exact members and option-aware candidate selection tested; generated roots and native disk identity/migration open. |
| Windows/Linux transfer or explicit incompatibility | open | No native pair tested; docs' interoperability note is not transfer evidence. |
| Native missing feature requires proof | open | No feature marked N/A; actual FDS option/version behavior must be captured. |
