# CORE-fceumm / #52

**Implemented-automated; live Windows acceptance open.** Variants: `fds`, `nes`.
Dependencies reviewed: #5/#13; installation/discovery/launch/RetroArch seams
from #9/#12/#16/#145 are reused, not replaced.

[Pinned core documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/fceumm.md)
documents frontend `.srm` and serialization. The table resolves
`<content stem>.srm` and frontend state slots, not arbitrary disk-image writes.
FDS disk modification semantics outside the frontend SRAM remain unvalidated;
no shared-image fallback is permitted.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM mapping | open | Research pins are not installed DLL versions; `fds`/`nes` mappings need actual RomM metadata |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Both variant fixtures exercise `.srm`, slots quick/1/42/auto and PNG paths; playable battery/disk progress and load/resume remain open |
| Effective roots, overrides, region/member identity and containers | automated-only | Existing config resolver plus exact member-bound adapter; custom disk containers refused; actual generated 8.3.1 roots/appendconfig and disc identity remain open |
| Real Windows/Linux transfers or explicit incompatibility | open | Version/member/OS mismatch refusal is fixture evidence only; no compatible live pair |
| Authoritative proof for native missing features | open | No missing feature claimed N/A; binary-specific capability still needs evidence |

See [shared source, root, fixture and recovery evidence](core-b2-evidence.md).
No migration, UI change or live Windows round trip was performed.
