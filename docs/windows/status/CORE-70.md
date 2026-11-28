# CORE-70 / #70: hatari

**Partial; implemented-automated, not Windows support.** Variant: `atarist`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Hatari docs establish states and system-root `hatari.cfg`, not an exclusive
battery file. Writable floppies/HDD ownership and filenames remain unknown.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Research revisions are pinned; installed binaries and RomM IDs are unavailable. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Per-variant state/PNG paths and byte fixtures; battery layout unknown and refused. |
| Effective roots, overrides, region/member identity and containers | automated-only | Existing config layers and loaded-member fixture; disks/HDD refused. Effective 8.3.1 generator and native disk naming remain open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native runtime or transfer; exact version/OS guards are fixtures only. |
| Authoritative native absence before N/A | open | No native absence claimed; unverified disk saves are not N/A. |
