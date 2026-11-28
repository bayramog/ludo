# CORE-freej2me / #56

**Unknown native-save layout; automated refusal implemented.** Variant: `j2me`.
Dependencies #5/#13; #9/#12/#16/#145 contracts reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/freej2me.md)
explicitly distinguishes Java-owned saves under the frontend save directory
from frontend SaveRAM: saves persist, but frontend save/state handling is
unsupported. RMS suite identity, Java runtime behavior, precise directory/file
names and record ownership are not established here. No whole Java userdata
directory is packed, and no fictional `.srm` or `.state` is enabled.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | Core DLL, Java/runtime versions and `j2me` suite/metadata identity unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | J2ME fixture refuses frontend states and generic saves; actual RMS persistence round trip open |
| Roots, overrides, region/member identity and containers | automated-only | Existing config resolver remains authoritative; Java RMS/container ownership explicitly unsupported; actual layout/overrides open |
| Real Windows/Linux transfers or incompatibility | open | Java suite/version/OS compatibility not established |
| Authoritative native missing-feature proof | open | Frontend states are documented absent, but native RMS saves exist; DLL-specific N/A cannot close the issue |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows RMS transfers, unrelated-suite preservation and recovery remain open.
