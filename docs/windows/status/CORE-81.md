# CORE-81 / #20

**Partial: implemented-automated; live Windows acceptance open.** Variant: `zx81`.
Dependencies #5/#13 and F2/F3 adapters were inspected; no parallel adapter added.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/81_libretro.info)
reports version `1.0a`, `savestate=true`, `libretro_saves=false`.
No `.srm` support is inferred; tape/disk modifications remain unverified.
The effective root and override contract, exact source pins, fixtures and
recovery boundaries are in [shared evidence](../retroarch-core-evidence.md).

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM mappings | open | Source versions pinned; installed DLL/runtime and RomM `zx81` file/platform identity unknown. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Variant fixture covers state zero/42/auto and PNG bytes; battery explicitly unknown/refused, not native N/A. |
| Effective roots, overrides, region/member, special containers | automated-only | Generated-config resolver, exact member and shared-container refusal; actual 8.3.1 launch config/tape writes open. |
| Real Windows/compatible Linux transfers | open | No device, native load or evidenced version/OS pair. |
| Authoritative proof for missing native features | open | `libretro_saves=false` is not proof of no writable native storage; binary validation required. |

# CORE-81 / #81: mame2010

**Partial; implemented-automated refusals, not Windows support.** Variants:
`mame`, `segastv`. [Research, source pins and recovery](../core-b3-evidence.md).
Docs specify `SAVEDIR/mame2010/{nvram,memcard,image,cfg,...}`. Pinned
metadata explicitly declares `savestate=false`; resolver refuses states.
This source declaration is not proof about an unobserved installed binary.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Actual core/runtime hashes and per-driver mappings unavailable. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Both variants refuse unsupported-source states and unknown/shared NVRAM paths. Native driver save behavior remains open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Both variant config/refusal fixtures; bulk memcard/image trees refused. Exact 8.3.1 generated roots open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No live core or transfer; source serialization refusal only. |
| Authoritative native absence before N/A | open | Exact installed version must corroborate `savestate=false` before closing native states as N/A. |
