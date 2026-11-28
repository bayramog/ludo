# CORE-71 / #71: hatarib

**Partial; implemented-automated, not Windows support.** Variant: `atarist`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
hatariB docs describe modified floppy copies/overlays in the save root,
`hatarib.nvram` in the system root and virtual HDDs. These are not generic SRAM.
Pinned RetroBat options enable floppy saving and initially disable the HDD.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Installed binary versions/hashes and server mappings unavailable. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | State/PNG fixture paths; writable disk/overlay naming and codec open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Layered configuration and explicit member; shared disk/NVRAM fallback refused. Effective 8.3.1 generator remains open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native round trips; source declarations are not runtime evidence. |
| Authoritative native absence before N/A | open | Disk saving is documented, not absent; unsupported adapter is not native N/A. |
