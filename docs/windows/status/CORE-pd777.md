# CORE-pd777 / #112

Status: **implemented-automated, source-backed refusal**. Variant: `cassettevision`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[PD777 docs](https://docs.libretro.com/library/pd777/) report both Saves and
States absent and directories `None`. No fictitious battery or state path is
returned. This documentation is native-feature evidence, but the installed
RetroBat binary/version has not been pinned or executed.
Second-pass [pinned libretro source](https://github.com/mittonk/PD777/blob/13910d1cf8b139b7560fc61f7a2e0f6c95e407e5/source/libretro/libretro.cpp)
identifies `PD777` version `1.01.01`, returns zero serialization size, false
serialize/unserialize, NULL memory data and zero memory sizes. Thus frontend
saves/states are absent in this source revision, rather than merely unknown.
The existing fixture refuses both; installed-version N/A closure remains open.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest fixture checked; actual binary/hash and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Every artifact class explicitly refused in the variant fixture; no native round trip claimed. |
| Effective roots, overrides, region/member and containers | automated-only | No invented directories; refusal tested. Actual installed-version capabilities open. |
| Windows/Linux transfer or explicit incompatibility | open | No native version pair tested. |
| Native missing feature requires proof | open | Docs support absent features, but installed-version proof is required before N/A closure. |
