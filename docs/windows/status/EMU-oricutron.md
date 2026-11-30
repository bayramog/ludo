# EMU-oricutron / #204

**unknown; native save/state implementation remains open.**
Variant: `oricatmos: oricutron`. Dependencies reviewed: #5, #16, #13.

The researched generator launches `oricutron.exe` from its configured directory,
edits `oricutron.cfg` and selects `--disk` for `.dsk` or `--tape` for other
content. It does not establish output filenames, writable disk/tape ownership
or native snapshot slots. Upstream source inventory contains a `snapshots`
directory, which is not proof of an installed runtime's effective snapshot
root, slot scheme or per-game state compatibility.

Second-pass immutable upstream source
`002279fce9fa756d1d63cdc40ae97939eb7de7ed` establishes native snapshot
existence: `save_snapshot` writes an `OSN\0` block header and machine/tape
data to the supplied filename using binary output. `gui.c:savesnap` obtains
directory and filename from the Save Snapshot requester; initialization uses
`mkpath(snappath, "snapshots")`. This is user-named storage, not a per-ROM
numbered-slot contract. It is an upstream revision, not the installed version.
Writable disk/tape content must not be treated as an exclusive game save.
Without the selected snapshot/media identity, the exact-variant fixture must
continue refusing writes; no native absence/N/A claim is justified.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping | open | Disk/tape argv research only; actual runtime/config/media identity and server mapping unknown. |
| Per-game discover/upload/restore without shared-data loss | open | Writable media and outputs unproven; explicit unknown refusal, no disk/tape bulk restoration. |
| State slots, compression, version compatibility / N/A | open | Native snapshot header and user-selected destination are source-backed; per-title naming, installed version/codec compatibility unresolved; no N/A claim. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No runtime/device/account evidence. |
| Per-variant fixtures and live evidence | automated-only | Exact `oricatmos/oricutron/oricutron` selection refuses without writes; live open. |

Sources: [pinned inventory](../sources/README.md),
[researched generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/Oricutron.Generator.cs),
[immutable snapshot source](https://github.com/pete-gordon/oricutron/blob/002279fce9fa756d1d63cdc40ae97939eb7de7ed/snapshot.c),
[immutable snapshot UI/default path](https://github.com/pete-gordon/oricutron/blob/002279fce9fa756d1d63cdc40ae97939eb7de7ed/gui.c).
See [batch evidence](../native-save-evidence.md) for source/version boundaries
and verification. No native unsupported-feature inference was made.
