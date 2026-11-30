# CORE-cap32 / #36

**Partial: implemented-automated frontend states; native disk/SNA handling open.**
Variants: `amstradcpc`, `gx4000`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/cap32_libretro.info)
reports `v4.2.0`, states/saves true.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/caprice32.md)
identify internal name `cap32` and native `'content-name'#.SNA` snapshots in
the loaded content directory. This is not evidence of `.srm` battery files;
native SNA slot numbering/auto/quick mapping and disk-write ownership remain
unresolved. The helper admits frontend `.state` names only.
See [shared evidence](../retroarch-core-evidence.md) for reused paths/contracts.

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Windows versions and RomM mappings | open | DLL/runtime and both authoritative CPC/GX4000 platform/member mappings unverified. |
| Battery/states/thumbnails | automated-only | Both frontend state/PNG fixtures pass; battery/disk and native `.SNA` format/slots remain open/refused. |
| Roots, overrides, identity and containers | automated-only | Effective frontend configs/member and shared disk/subsystem refusal; native content-directory snapshot/writeback evidence open. |
| Windows/Linux transfer evidence | open | No native disk/snapshot load or compatible version/options pair. |
| Missing native-feature proof | open | Native save capability reported; unsupported native SNA/disk mapping is not N/A. |
