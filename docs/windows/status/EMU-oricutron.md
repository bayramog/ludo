# EMU-oricutron / #204

**unknown; native save/state implementation remains open.**
Variant: `oricatmos: oricutron`. Dependencies reviewed: #5, #16, #13.

The researched generator launches `oricutron.exe` from its configured directory,
edits `oricutron.cfg` and selects `--disk` for `.dsk` or `--tape` for other
content. It does not establish output filenames, writable disk/tape ownership
or native snapshot slots. Upstream source inventory contains a `snapshots`
directory, which is not proof of an installed runtime's effective snapshot
root, slot scheme or per-game state compatibility.

Writable disk/tape content must not be automatically treated as an exclusive
game save. Native snapshot existence/format/version and its user-selected
destination need authoritative evidence before support or N/A is recorded.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping | open | Disk/tape argv research only; actual runtime/config/media identity and server mapping unknown. |
| Per-game discover/upload/restore without shared-data loss | open | Writable media and outputs unproven; explicit unknown refusal, no disk/tape bulk restoration. |
| State slots, compression, version compatibility / N/A | open | Native destination/naming/format/version evidence not established; no N/A claim. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No runtime/device/account evidence. |
| Per-variant fixtures and live evidence | automated-only | Exact `oricatmos/oricutron/oricutron` selection refuses without writes; live open. |

Sources: [pinned inventory](../sources/README.md),
[researched generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/Oricutron.Generator.cs),
[upstream project](https://github.com/pete-gordon/oricutron).
See [batch evidence](../native-save-evidence.md) for source/version boundaries
and verification. No native unsupported-feature inference was made.
