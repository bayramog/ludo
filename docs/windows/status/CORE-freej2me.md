# CORE-freej2me / #56

**Native RMS path settled; suite ownership/transfer remains unknown.** Variant: `j2me`.
Dependencies #5/#13; #9/#12/#16/#145 contracts reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/freej2me.md)
explicitly distinguishes Java-owned saves under the frontend save directory
from frontend SaveRAM: saves persist, but frontend save/state handling is
unsupported. The second pass reviewed [core path transport](https://github.com/hex007/freej2me/blob/eb4ac87e9a0b212ba701691eb67ee4892b2b1173/src/libretro/freej2me_libretro.c),
[suite naming](https://github.com/hex007/freej2me/blob/eb4ac87e9a0b212ba701691eb67ee4892b2b1173/src/org/recompile/mobile/MIDletLoader.java)
and [RMS storage](https://github.com/hex007/freej2me/blob/eb4ac87e9a0b212ba701691eb67ee4892b2b1173/src/javax/microedition/rms/RecordStore.java).
Native records live at `<frontend save directory>/freej2me/rms/<suite>/<record store>`
(system directory fallback when the save directory is empty). The suite is
the display name from `MIDlet-1`, with colons removed, **not** the JAR basename
or vendor-qualified MIDlet identity. Distinct JARs can therefore share storage.
The records have 16-bit version/next-ID/count and length-prefixed entries;
ownership and format-aware transfer remain unimplemented. The shared policy
now explicitly reports this reason and fixtures preserve colliding-suite data.
No whole Java userdata directory or fictional `.srm`/`.state` is enabled.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | Core DLL, Java/runtime versions and `j2me` suite/metadata identity unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | J2ME fixture refuses frontend states and generic saves; actual RMS persistence round trip open |
| Roots, overrides, region/member identity and containers | automated-only | Source establishes native path/suite derivation; RMS/colliding-suite copying explicitly refused; Java/runtime and 8.3.1 overrides remain open |
| Real Windows/Linux transfers or incompatibility | open | Java suite/version/OS compatibility not established |
| Authoritative native missing-feature proof | open | Frontend states are documented absent, but native RMS saves exist; DLL-specific N/A cannot close the issue |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows RMS transfers, unrelated-suite preservation and recovery remain open.
