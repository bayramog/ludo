# Managed frontend metadata contract

`romm_sync_engine.frontend_metadata.MetadataExporter` implements the shared
one-way export contract for #14. Both transports expose the same
`LudoBackend.preview_frontend_metadata`, `apply_frontend_metadata` and
`recover_frontend_metadata` coroutine methods. No shell branches, generated
artifacts, UI changes, RomM uploads, launch changes or lifetime policy are added.

## Adapter boundary

Pass an absolute `gamelist.xml` in an **existing platform directory**, an opaque
stable RomM instance ID (UUID or hash, never credentials/URLs), and the **complete**
desired set of normalized records for that source and target:

```python
games = [{
    "rom_id": 42,
    "path": r".\Game & one.zip",
    "fields": {"name": "RomM title", "desc": "RomM description",
               "image": "./media/cover.png"},
}]
preview = await backend.preview_frontend_metadata(
    gamelist, source_id, games, case_sensitive=False)
result = await backend.apply_frontend_metadata(
    gamelist, source_id, games, preview["token"],
    frontend_closed=True, case_sensitive=False)
```

Installation selection, stable instance ID persistence and authoritative RomM
field mapping belong to the metadata adapter/installation profiles in #9.
RetroBat/ES-DE/EmuDeck discovery and concrete export integration belong to
#18/#19/#147. This contract is callable now, but is not automatically connected
to library refresh/download or a new UI button. Never feed it a partial library
page: omission means removal from this source/target.

Supported managed fields: `name`, `desc`, `rating`, `releasedate`, `developer`,
`publisher`, `genre`, `players`, `image`, `thumbnail`, `video`, `marquee`.
The adapter supplies frontend-formatted strings; only existing, nonempty local
media may be referenced. No downloader is introduced. It must finish/validate
downloads and atomically promote them from `.part`/`.partial`/`.tmp` names first.
Missing/incomplete replacements produce explicit preview warnings and retain
the previous managed reference. Media bytes are never overwritten or deleted
by this contract. Unreferenced managed media is returned as `stale_media` for
inspection, not automatic cleanup. ROM files are not written either.

Relative paths accept Windows separators, emit forward slashes, and reject
drive/UNC/absolute paths, parent traversal and invalid XML text in adapter input.
Windows targets also reject reserved device names and illegal filename characters.
Existing frontend-owned absolute/UNC/parent-relative paths are preserved; path
aliases are compared without adopting their entries. Media symlinks escaping the
platform directory and symlink metadata destinations are rejected.
The default path comparison follows the native OS: Windows is case-insensitive,
Linux is case-sensitive. Use `case_sensitive=False` to simulate a Windows target.
The installation adapter must additionally validate frontend/emulator-specific
filenames and media formats.

## Ownership, preview and concurrent writes

`.ludo-metadata.json` schema 1 records `source:rom_id` and the **last value
actually written** for each managed field, including path. The XML `ludoId`
extension permits matching a user-renamed path; the ledger path is the fallback
when a frontend drops the extension. Do not use the frontend scraper's `id`
attribute as RomM identity. Native frontend preservation of `ludoId` is not yet
verified. If both marker and path disappear/change, the exporter retains the
ledger and reports a conflict rather than recreating a duplicate.

Fields only change when they still equal their ledger baseline. User-edited,
removed, newly added, attributed or nested fields survive. Favorites, play counts,
scraped IDs, other attributes/elements, mixed field tails, XML comments and
processing instructions (including outside the root) remain frontend-owned.
Carriage returns in field text are escaped so CR/CRLF values survive XML parsing
and do not falsely become user-edit conflicts.
An edited game is not deleted; unowned path collisions are not adopted.
Conflicts stay visible on subsequent previews rather than silently relinquishing
ownership. Reverting a field to its baseline explicitly allows future management.
New sources and different platform directories have separate identities/ledgers.

Preview returns changes, conflicts, media warnings, stale media, `changed` and
an opaque token. It creates only a persistent lock file, not XML, ledger or
backups. Repeated identical apply is byte-idempotent and creates no new backup.
Apply recomputes the preview and rejects changed XML/ledger/input/media bytes.
Conflicting user fields are preserved while independent safe fields may update.
Inspect the returned conflicts; a successful transaction is not proof of a
conflict-free export.

**Close the frontend and stop scrapers before apply/recovery.** The required
`frontend_closed=True` is a caller assertion, not process discovery or a new
background policy. A native `ProcessLock` excludes cooperating Ludo writers.
Immediate pre-replace and final pair checks detect external writes; rollback
revalidates the restored pair before removing its journal and avoids overwriting
a detected external edit. Arbitrary frontend processes do not honor
this lock, and portable filesystems have no compare-and-swap rename. There is
still a check/replace race against an actively writing frontend; exporting while
it runs is unsupported. No live concurrent-writer safety claim is made.

## Backup, migration and rollback

Each changed export first writes/fsyncs an exact XML/ledger preimage and
`transaction.json` to `.ludo-metadata-backups/<transaction-id>/`, then atomically
publishes `.ludo-metadata-transaction.json`. Only then are complete UTF-8 XML
and ledger bytes staged beside their destinations, fsynced and replaced with
`os.replace`. These two files are **not** jointly atomic. The journal makes
interruption recoverable; the adapter must not reopen the frontend mid-transaction.
Backups are retained and their path is returned; no retention policy deletes them.

An ordinary failed write rolls back either installed file only if it still
matches the transaction's after-image. A killed process leaves the journal:
preview/apply refuse until `recover_frontend_metadata(gamelist, True)` restores
both preimages. Even a crash after the ledger replacement but before journal
removal rolls back, making retry safe. If another writer changed a file,
recovery refuses and retains that data, the journal and backups for manual
reconciliation. OS sharing/permission errors and malformed XML/ledger errors
propagate through both transports. Power-loss durability needs live evidence;
file fsync alone does not establish filesystem/directory durability on every OS.

For an existing unmanaged gamelist, initial schema-1 export preserves all
existing entries and refuses path collisions; there is no automatic adoption
or destructive settings migration. Unknown ledger schemas fail explicitly.
To roll back a completed export or migrate back to an older application:
close the frontend, copy aside current XML/ledger/journal, restore **both**
preimage files from the same backup, remove a file only when `transaction.json`
records its preimage as absent, and reconcile/remove a pending journal only
after the pair is restored. Do not restore just the XML or mix backup generations.
Preview again before resuming. Backups and XML may contain private library
metadata; keep them within the user's installation and do not attach them to
public issue reports.

## Evidence boundary

The portable fixture tests cover Windows separators/case collisions/device names,
long Unicode target directories, absolute/UNC/extended-path aliases, XML/CRLF,
idempotence, edits/removal/renames, isolated targets/sources, incomplete/stale
media, token conflicts, native lock ownership, failed replacement, exact backup
and child-process crash recovery after either replacement, sharing-error recovery
retry and completed-export paired backup rollback. The dedicated workflow runs the contract on
Ubuntu and Windows with Python 3.11/3.13 without a POSIX test runner.
Adding that workflow is not evidence it has run. No Windows 11 frontend, emulator
or RetroBat variant has been validated here; its manifest is inventory, not
support. Native games, storefronts, source ports and fantasy consoles are excluded.
