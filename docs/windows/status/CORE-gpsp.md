# CORE-gpsp / #67

**Implemented-automated; live Windows acceptance open.** Variant: `gba`.
Dependencies reviewed: #5/#13; #9/#12/#16/#145 contracts reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/gpsp.md)
documents `<content name>.srm`, states, and lack of frontend SaveRAM autosave
interval support. The source library name is `gpSP`, not a title-cased guess.
The adapter requires a closed owner; it does not infer in-session persistence.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM mapping | open | Actual runtime/core DLL hashes and RomM `gba` mapping unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | GBA SRAM pack/restore/backup, slots quick/1/42/auto and PNG paths; live save flush/load remains open |
| Effective roots, overrides, region/member identity and containers | automated-only | Config resolver, `gpSP` sorting and exact member identity; unknown/shared formats refused; actual 8.3.1 config still required |
| Real Windows/Linux transfers or explicit incompatibility | open | Conservative version/OS rejection is not a compatible runtime pair |
| Authoritative proof for native missing features | open | Autosave-interval limitation documented at research revision, not validated in shipped DLL; no issue-level N/A claim |

See [shared source, root, fixture and recovery evidence](core-b2-evidence.md).
Live Windows round trips remain open; no content migration or shell changes.
