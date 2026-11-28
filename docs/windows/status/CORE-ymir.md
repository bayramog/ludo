# CORE-ymir / #144

**Implemented-automated at a pinned Emir source revision; bundled identity remains open.**
Variant: `saturn`.

[Current pinned libretro documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/ymir.md)
and [core metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/ymir_libretro.info)
describe the manifest core ID `ymir` as library **Emir**, with saves/states,
disc control and configurable virtual/host RTC. Docs provide no effective
backup filename or per-game ownership. The second pass retrieved the linked
[Emir source at `8174cbb`](https://git.libretro.com/libretro/emir/-/blob/8174cbbeea4070654841cdd4604361b3eee8fdd1/apps/ymir-libretro/src/libretro.cpp).
`retro_load_game` initializes a fresh 256-Kbit internal backup RAM buffer;
`retro_get_memory_data/size` exposes it as `RETRO_MEMORY_SAVE_RAM`, explicitly
delegating per-content `.srm` persistence to RetroArch. This is not standalone
Ymir's backup layout. The same source separately reads/writes fixed
`<effective save directory>/smpc.bin` for RTC, language and area code. That
shared file is excluded; requesting it as a battery part refuses before writes.
Fixtures exercise `.srm` round trips while preserving `smpc.bin`, `backup.bin`
and another game's SRAM. They require the actual library name and generated
root, and do not establish which Emir revision RetroBat 8.3.1 bundled.
The pinned metadata's launch extensions exclude `.bin`; a CUE's same-stem raw
track is therefore not counted as a second launchable game by the ownership
scan. A fixture preserves that track while transporting only SRAM/state bytes.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Manifest pinned, but bundled Ymir/Emir binary identity/version and Saturn RomM/member mapping unknown. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Source-backed per-content `.srm` and quick/42/auto naming/byte fixtures; paired PNG writer. Actual core loads, bundled SRAM revision and native RTC behavior remain open. |
| Effective roots, overrides, region/member identity and containers | automated-only | `saturn` generated-root/override/member fixtures; fixed shared `smpc.bin` excluded and non-SRAM parts refused. Bundled aliases/options/save roots remain open. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native core/version/OS pair. Exact envelope version differences and all unproven cross-OS restores refuse. |
| Native missing features have authoritative proof, not invented N/A | open | Source proves native internal backup and shared SMPC persistence; the latter's unsupported synchronization is not native absence. |

[Shared evidence](../core-save-evidence.md) supplies fixture/recovery
contracts and the unconnected production-runtime boundary. This issue is
recorded **implemented-automated**, not live-supported or native-not-applicable.
