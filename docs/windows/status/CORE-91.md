# CORE-91 / #91: mednafen_saturn

**Partial; implemented-automated, not Windows support.** Variant: `saturn`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Beetle Saturn docs specify `.bkr`, `.bcr`, `.smpc` and frontend states.
RetroBat's pinned options enable shared internal/external saves. Shared
basenames, backup-card merge and RTC ownership remain open; generic `.srm`
and whole-card copying are refused.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Installed runtime/core hashes and disc/region metadata unavailable. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | State/PNG slot fixtures; shared backup/RTC file transport intentionally not admitted. |
| Effective roots, overrides, region/member identity and containers | automated-only | Existing layers/member contract; shared defaults researched and refused. Native save naming and 8.3.1 generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native card/state load or Windows/Linux transfer. |
| Authoritative native absence before N/A | open | Documented save formats are not absent merely because safe merge is unimplemented. |
