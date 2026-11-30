# EMU-cemu (#161)

**Implemented-automated: effective MLC plus title/account-aware save envelopes.**
Variant: `wiiu` (no manifest core). No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | automated-only | Reads generated XML `mlc_path`; final launch override wins. Requires exact F3 identity, installation ID, caller-verified title ID and selected persistent account. Installed executable/build, metadata extraction integration and RomM platform binding remain open. |
| Discover/upload/restore without unrelated shared data | automated-only | `CemuSaveAdapter` reuses `cemu_saves.unit/pack/restore`: one title's meta/common/selected account only; other games/accounts survive. Packs a hashed F3 envelope, not legacy RomM bytes. Actual upload/RPC routing remains open. |
| State slots/compression/version compatibility or evidenced N/A | open | No versioned proof of native state absence was established, so states are unknown, not N/A. Save envelopes require exact runtime/core versions and title-bound format; no cross-OS permission is enabled. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | automated-only | Injected writer callback rejects discovery/pack/restore while active. Tests verify unique backups, failed-rename rollback, malicious title payload refusal and symlink refusal. Native process identity, Windows sharing/power-loss behavior, live offline/RomM and Linux transfers remain open. |
| Fixtures/live evidence for every variant | automated-only | Wii U root, title/account remapping, unrelated data preservation, metadata-only absence, identity/version rejection and write-failure fixtures. Live evidence remains open. |

Sources:
[RetroBat 8.3.1 portable/settings.xml](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/cemu/portable/settings.xml)
sets `../../saves/wiiu/cemu/mlc01`. Relative paths require the supplied emulator
working directory, **not** `portable/`. [Cemu v2.6 ActiveSettings.cpp](https://github.com/cemu-project/Cemu/blob/v2.6/src/config/ActiveSettings.cpp)
prioritizes launch MLC over configured MLC, then the default data root.
[Cemu v2.6 iosu_acp.cpp](https://github.com/cemu-project/Cemu/blob/v2.6/src/Cafe/IOSU/legacy/iosu_acp.cpp)
defines `usr/save/<high>/<low>/meta`, `user/common` and `user/<persistent-id>`.
These are format references, **not a claim that RetroBat ships Cemu 2.6**.

`format=cemu-account-v1:<16-hex-title-id>`, `kind=save`, `slot=account`;
only game/demo categories 00050000/00050002 are accepted. The account is an
explicit local target; archives normalize it to 80000001 as the existing format
does. Common data is intentionally shared by accounts of this one title.
Whole MLC/NAND is never a generic file save. Compatibility validates the exact
member/file ID, runtime/core versions, format and OS before writes.

No installation-wide capability is promoted, no automatic RPC integration or
legacy payload migration occurs. Restore retains unique sibling backups; use
existing F3 recovery guidance in [F3-01](F3-01.md). Removing this opt-in seam
does not move legacy data; preserve current saves and backups before rollback.
Fixtures are `test_retrobat_saves.py` and existing `test_cemu_saves.py`.

Second-pass safety correction: link/reparse checks cover every ancestor,
including ancestors **above** an externally configured MLC. A link containing
`mlc01` could previously redirect the title/account restore into another
installation. The new fixture rejects discovery, pack and restore through that
alias and verifies the unrelated original remains unchanged.
