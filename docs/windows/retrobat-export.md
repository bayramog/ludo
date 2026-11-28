# RetroBat gamelist export

This is an explicit, incremental adapter, not a Windows support announcement.
It does not discover installations, relocate ROMs, launch emulators, export
native games/storefronts/source ports/fantasy consoles, or change backend lifetime.
The RetroBat manifest remains an inventory, not a support claim.

## Shared backend contract

Both shells expose the same `LudoBackend` coroutine methods:

| Method | Arguments | Result |
| --- | --- | --- |
| `preview_retrobat_export` | absolute effective system path, selections | `success`, review `token`, `changes`, `preserved` |
| `export_retrobat_games` | same path/selections, review token | `success`, `changed`, backup ID |
| `recover_retrobat_export` | same path, optional backup ID | `success`, `recovered` |

Selections are `[{"rom_id": 18, "entrypoint": "Game.m3u"}]`. Omit `entrypoint`
for a single-file installed ROM. A directory/multi-file ROM requires exactly
one existing relative launcher file or playlist, inside the installed directory.
The adapter does not infer a launch file from disc/track filenames or generate
playlists. Sidecar tracks are not separate gamelist entries.

Supply the **effective system ROM directory**, not the RetroBat installation
root or a default `roms/<slug>` guess. Custom drives, UNC roots and user system
paths are respected. Missing directories and ROMs fail instead of creating a
replacement installation. Discovery/profile selection belongs to #12/#9;
the generic export UI and manager belong to #14. Those contracts were absent
at the assessed base, so this branch provides explicit-path RPC integration,
not a new setup/export UI or a competing installation resolver.

Metadata comes from the authenticated RomM detail endpoint; covers use the
existing authenticated large-cover cache. A failed/partial cover aborts the
whole plan. A connection change during metadata/cover fetching aborts instead
of mixing source identities. The backend never posts metadata back to RomM. Recovery works
offline and does not require a RomM login.

## Fields and identity

RomM title/summary map to `name`/`desc`; genres/developers/publishers map to
`genre`/`developer`/`publisher`. Release dates become `YYYYMMDDT000000`;
`total_rating` on RomM's 0-100 scale becomes RetroBat's 0-1 `rating`;
`player_count` becomes string `players` (including ranges).
CRLF and bare CR in metadata are normalized to XML's LF representation so a
reload does not mistake unchanged exported text for a user edit.

The backend exports covers as `image`. The engine adapter also accepts complete
PNG/JPEG bytes for `thumbnail` and `marquee` when a caller has those resources.
There is no speculative mapping of videos, manuals, fanart or achievements.
Unknown/frontend fields, favorites, play history, emulator/core choices, custom
attributes, folders, comments and in-document processing instructions remain untouched.

Identity is a hash of the RomM base URL plus its positive ROM ID, recorded in
`<system>/.ludo-retrobat/ledger.json`. The frontend's own `id` attribute is not
repurposed. Keep the RomM URL stable; changing it is a new source identity and
cannot silently take ownership of a previously managed path.

An existing unowned field is preserved. A field is updated only while it equals
the last exported value. User modifications and deletions become protected
fields; later exports do not reclaim them. An ID-based ROM rename moves its
managed entry, keeping frontend statistics. User path moves, duplicate
case-insensitive paths, duplicate IDs, and rename collisions require intervention
instead of creating duplicate entries or choosing a winner.
Path identities use Windows pathlib-style lowercase, not Unicode casefold
expansion that would conflate distinct names such as sharp-s and `ss`.
Extended drive/UNC prefixes are normalized after native resolution; ambiguous
drive-relative paths and Windows-reserved launch filenames are rejected.

## Writes and recovery

Preview writes no frontend files. Its token includes old gamelist/ledger bytes,
the proposed metadata/media and observed managed-media content hashes.
Changed input or concurrent frontend edits
invalidate the token. Apply uses the existing cross-platform process lock and
refuses while EmulationStation is running; preview remains available while open.
Process-inspection permission failures are errors, not proof the frontend closed.
The adapter never stops the frontend or changes its service/tray policy.

Media filenames include source, ROM ID, field and content hash. PNG/JPEG media
is verified and fully decoded under Pillow's image-size limits before mutation,
and installed before XML references it. Replaced/deleted managed artwork becomes
protected, without blocking unrelated metadata updates or reinstalling deleted
art. Preserved frontend art does not cause unused incoming media to be installed.
Missing input rows and old media are retained, not
deleted. An interrupted/conflicting plan may leave unreferenced immutable media;
automatic garbage collection/deletion is deliberately outside this adapter.

Each changed export keeps an exact before/after backup at
`.ludo-retrobat/backups/<backup-id>.json` and a pending transaction journal.
Gamelist and ledger are individually written with same-directory temporary
files, flush/fsync and atomic replacement. A failure or process interruption
leaves `pending.json`; further exports refuse until recovery. Recovery restores
the exact previous bytes (or absence) only if both files still match recorded
before/after states. Apply and recovery recheck each file immediately before
mutating it, including after the final process check and journal creation.
Unexpected frontend edits leave the journal intact and
return a conflict; preserve these files and resolve manually rather than force
restoring over new edits. Backup rollback likewise refuses later changes and
is resumable if interrupted.

For upgrade, keep the ledger/backups with the system directory; only schema
version 1 is accepted. To undo the last export before downgrading, call recovery
with its backup ID while RetroBat is closed. Media is retained during rollback,
so restored user references remain available. No pre-existing gamelist migration
is required: its unowned fields are protected on first export.

Atomic replacement is not an atomic compare-and-swap against an uncooperative
frontend. Keep RetroBat closed for the entire write/recovery. Checks catch
observed concurrent edits, not every possible process-start/write race or
power-loss/storage-controller failure. Live frontend shutdown/save behavior
remains an acceptance gate.

## Evidence sources

The synthetic fixture is
`engine/tests/fixtures/retrobat/gamelist-user-edits.xml`, not a real device capture.
Design references are RetroBat's
[GAMELISTS.md](https://github.com/RetroBat-Official/emulationstation/blob/master/GAMELISTS.md)
and [MetaData.cpp](https://github.com/RetroBat-Official/emulationstation/blob/master/es-app/src/MetaData.cpp).
These moving references were not fetched or release-validated during the second
review; they are not executed acceptance evidence or proof of a particular release.
The program's pinned RetroBat 8.3.1 inventory is not converted into support
evidence. See [F4-02 status](status/F4-02.md) for the remaining device checks.
