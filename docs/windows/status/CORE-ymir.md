# CORE-ymir / #144

**Unknown bundled save layout; state naming has automated-only fixtures.**
Variant: `saturn`.

[Current pinned libretro documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/ymir.md)
and [core metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/ymir_libretro.info)
describe the manifest core ID `ymir` as library **Emir**, with saves/states,
disc control and configurable virtual/host RTC. Docs provide no effective
backup filename or per-game ownership. The linked Emir source could not be
retrieved at the attempted raw URL (404). Neither standalone Ymir paths nor
guessed `Ymir` folders/`.srm` are accepted as libretro evidence. Battery
operations explicitly refuse unknown containers; state fixtures require the
caller to supply the actual library name and effective generated state root.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Manifest pinned, but bundled Ymir/Emir binary identity/version and Saturn RomM/member mapping unknown. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Frontend quick/42/auto naming/byte fixtures and paired PNG writer only; battery layout, actual state loads and native RTC behavior unknown. |
| Effective roots, overrides, region/member identity and containers | automated-only | `saturn` generated-root/override/member fixtures; unknown backup container refused. Actual bundled aliases/options/save roots remain open. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native core/version/OS pair. Exact envelope version differences and all unproven cross-OS restores refuse. |
| Native missing features have authoritative proof, not invented N/A | open | Docs say saves exist; unknown source/layout cannot be treated as missing native features. |

[Shared evidence](../core-save-evidence.md) supplies fixture/recovery
contracts and the unconnected production-runtime boundary. This issue is
recorded **unknown**, not supported or native-not-applicable.
