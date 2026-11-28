# RetroBat 8.3.1 inventory (F0-04)

**Inventory, not a Windows support claim.** Native games, storefronts, source
ports, pinball simulators and fantasy consoles are excluded. Mixed loaders
require title-specific review before inclusion. No background/tray/service
policy, frontend discovery, emulator launching or save writes are introduced.

## Artifacts and generation

[support-matrix.json](support-matrix.json) is generated schema v2, using the
unmodified, byte-pinned [sources](sources/README.md). It enumerates **244 active
system rows and 706 emulator/core variants**:

| Classification | Systems | Variants |
| --- | ---: | ---: |
| Included hardware-emulation inventory | 167 | 598 |
| Excluded, with reasons | 71 | 93 |
| Review needed, with reasons | 6 | 15 |

Variant scope can be narrower than system scope. For example, Daphne's Hypseus
entry is included but its Singe engine requires review. `singe`, `exodos`,
`exowin3x`, `exowin9x`, `teknoparrot` and `lindbergh` are review-needed systems:
an arcade/computer label or a shortcut is not proof of hardware emulation.
The core-less `triforce/libretro` row stays review-needed without an invented
CORE issue. The core-less `ports/libretro` entry is excluded.

Every included variant links to its published fork EMU/CORE issue. Standalone
subcores link to their EMU issue, not to an unrelated libretro CORE issue.
The `adapters` index groups all system/subcore variants without merging evidence.
There are 217 linked runtime/core issue IDs, 213 used by included variants.
[tracking.json](tracking.json) preserves the publication receipts from
`feat/windows-baseline` (`036df0f` and its subsequent documentation commits);
these historical receipts are not fresh GitHub status/closure evidence.

From the repository root:

```sh
.venv/bin/python scripts/windows/generate-support-matrix.py
.venv/bin/python scripts/windows/generate-support-matrix.py --check
.venv/bin/python engine/tests/test_retrobat_inventory.py
```

Generation is offline and deterministic. It rejects either source hash changing,
missing included-variant issues, nonpositive/duplicate issue numbers and
inconsistent issue receipts. `--check`
checks both artifacts without writing. Regenerate artifacts with the script,
not by editing JSON. Artifacts are disposable source-controlled outputs:
review the diff and restore from the prior Git revision to roll back generation.
The tool never modifies application settings, saves, frontend configuration or
credentials; runtime backup/migration/failed-write recovery is not applicable.

## Identity and effective backend

Shared read-only contracts live in
`engine/romm_sync_engine/retrobat_inventory.py`. Both shells may consume them;
neither shell imports the other. They are not wired into launch/setup RPCs:
installation profiles and effective RetroBat overrides belong to #9, #12 and #16.

System inventory IDs preserve duplicate rows. The two excluded `starship` rows
are `starship` and `starship#2`; selecting the bare duplicate name fails rather
than silently choosing one. An explicit alias to `starship` can identify the
first row. Explicit user aliases map to inventory IDs;
comma-separated frontend platform tokens are retained separately and never
used as implicit aliases or RomM IDs.

`select_variant(system, emulator=..., core=...)` validates an explicit backend
selection. It rejects excluded/review-needed choices and ambiguous subcores.
Omitting `core` selects only a core-less variant, never an implicit sole core.
Colliding inventory/variant IDs and whitespace-padded system/emulator names
are rejected. Scope exclusions are case-insensitive; original identifiers,
paths and commands are preserved, not treated as Windows filenames.
Emulator/core attributes, declared defaults, incompatible extensions, command
templates and Windows path strings are retained verbatim. The helper does not
evaluate launcher precedence, execute templates, guess the default from list
order or choose an available fallback. Real installation/per-game override
precedence still needs versioned fixtures and live evidence in #12/#16.

## Authoritative RomM metadata

RomM platform IDs are local to a server/database, not frontend slugs or portable
constants. `resolve_romm_platform(platforms, platform_id=...)` or
`resolve_romm_platform(platforms, slug=...)` accepts the successful
`RomMClient.get_platforms()` `/api/platforms` response and an **explicit** user
selection/reviewed server alias. It returns that metadata row's numeric ID.
It fails on missing, malformed, duplicate or ambiguous metadata. No fuzzy name
match, frontend-slug fallback or hardcoded numeric mapping is attempted.

Tests use synthetic response-shaped fixtures, including different numeric IDs
for the same slug on different servers. They are not authoritative live
mapping evidence. All committed `romm_platform_id` fields remain null until an
actual server mapping is evidenced. An empty/error API response must never be
treated as a valid default mapping.

For mapping evidence, record the RomM version and capture only the required
`id`, `slug`, `fs_slug`, `name` fields from authenticated server metadata, plus
the explicit inventory-row selection and any alias rationale. Do not commit
tokens, credentials, private server URLs or the full library response. Multiple
server platforms sharing a frontend system require game-specific selection;
no row-wide default is inferred.

## Capabilities and manifest reconciliation

Every variant's native save and savestate capability is **unknown**. The pinned
manifest is an authoritative source for launch inventory only, not for native
features. Empty capability sources, null runtime versions and empty live
evidence are intentional; adapter availability or another system's result
cannot promote them to supported or unsupported.

A future capability record must identify the exact emulator/core/RetroArch
version, a versioned authoritative manual/source permalink, feature/format and
system/variant applicability. Native absence needs the same proof as native
presence. Ludo implementation and actual round-trip acceptance are separate
from native capability. The corresponding EMU/CORE issue owns per-variant
Windows evidence and any compatible Linux transfer.

[manifest-reconciliation.json](manifest-reconciliation.json) compares the pin
with upstream `fe51b2d`, fetched on 2026-11-28: **5 added systems, 2 removed
systems, 105 changed systems, 96 added variants and 53 removed variants**.
It lists 25 candidate variants without existing tracking coverage (including
the unresolved core-less entry). System fingerprints include all XML fields,
attributes and child order, so controller/launch/default/extension changes
cannot disappear behind unchanged names.

Duplicate suffixes describe positions within one snapshot, not stable identities
across revisions. `ambiguous_duplicate_systems` flags `starship`: the candidate
has only one row, so the positional removal of `starship#2` cannot establish
which original row survived. Reordering, insertion or removal of duplicate
rows requires explicit identity review before transferring any evidence.
`zinc` is removed and `psxarcade` appears, but they are not automatically equated. `model1`, `playdia`
and multiplayer entries also need individual review. Reconciliation decisions:
retain 8.3.1, retain duplicate rows, retain standalone subcores as separate
variants, do not transfer capability evidence across changed rows, and do not
adopt new entries without scope/issue/version review. This is complete drift
detection for the two recorded snapshots, **not a claim of latest-manifest
coverage**. Changing the pin is a separately reviewed inventory update.

## Validation and remaining acceptance

The native Linux/Windows Python 3.11/3.13 job in
[retrobat-inventory.yml](../../.github/workflows/retrobat-inventory.yml) checks
both generated artifacts and runs 19 fixture/selection/metadata tests. It needs
only the standard library and never touches a user profile or live emulator.
Existing general Linux, Decky, path/settings and locking jobs are unchanged.
Adding the Windows job is not evidence that it has run.

[status/F0-04.md](status/F0-04.md) records the actual local results and open
acceptance evidence. Full Windows 11 execution, authenticated RomM mappings,
native capability references and per-variant live round trips remain required.
