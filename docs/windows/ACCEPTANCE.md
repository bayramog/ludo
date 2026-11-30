# F5-04 acceptance evidence

The [generated matrix](acceptance-matrix.md) enumerates the pinned RetroBat 8.3.1
inventory: 244 rows (167 included, 71 excluded, 6 needing review) and 706
system/backend/core variants (598 included, 93 excluded, 15 needing review).
All 217 EMU/CORE receipts are retained across included and review-needed scope.
Review-needed variants remain open scope checks, not supported variants. Shared adapters never
substitute for individual variant evidence. Nothing in this inventory announces
Windows support. See [issue status](status/F5-04.md) for current limitations.

## Reproduction

The publication receipts were ported unchanged from `feat/windows-baseline`
at `b314fd1`. F0-04 owns the reviewed schema-v2 inventory and generator; the
inventory-only entry point delegates to that generator:

```sh
python scripts/windows/generate-plan.py --source /path/to/retrobat-8.3.1-es_systems.cfg
```

It rejects any source other than SHA-256
`ab9ddf3a05cc93d3d1b54f0d47e4e9796c0e3bb226857c45501f0422e5bc476a`.
It writes only `support-matrix.json`, atomically and with UTF-8/LF output; it
never generates issue-publication data or overwrites issue receipts. Use
`--output /path/to/inventory.json` to reproduce it without changing the checkout.
The evidence ledger separately fingerprints inventory bytes after CRLF-to-LF
normalization, so Windows Git checkout line endings do not invalidate the pin.
Any content or scope change still requires deliberate review.

```sh
.venv/bin/python scripts/windows/test_acceptance.py
.venv/bin/python scripts/windows/acceptance.py --write-report
.venv/bin/python scripts/windows/acceptance.py
.venv/bin/python scripts/windows/acceptance.py --require-complete
```

The default audit exits 0 only for structurally valid evidence and a fresh
report, while explicitly printing `acceptance OPEN` when evidence is missing.
`--require-complete` also requires the ledger's target to match checkout HEAD,
or an explicitly reviewed full SHA supplied with `--expected-commit <SHA>`.
It exits 1 for outstanding acceptance or a mismatched target and 2 for invalid
data or a stale report. A complete old ledger cannot accept a newer integration
commit. Keep evidence outside the frozen checkout when collecting proof for that
SHA, using `--ledger` and `--report`, then archive it without changing the tested
code. The report summarizes evidence for its recorded target, not other commits.
Use the final gate before declaring the program complete; a green
structural CI job is not this final gate. The Windows acceptance workflow offers
the same explicit `require_complete` dispatch input.

## Recording evidence

Edit `acceptance-evidence.json`, then regenerate the report. Set `target_commit`
to the full integration SHA being accepted. Never use a branch name or copy a
previous commit's live pass forward. The empty ledger intentionally records no
acceptance: missing entries are enumerated as open by the checker.

The ledger has four objects:

| Object | Keys and contents |
| --- | --- |
| `rows` | Included inventory row ID; `{status: "resolved", platform_id: <positive RomM numeric ID>, evidence: [<record IDs>]}`. Link a sanitized authoritative RomM response with server version; frontend platform strings are not RomM IDs. |
| `variants` | Exact variant ID from the report: `system/emulator/core` for libretro, `system/emulator` for standalone. Separate `save`, `savestate`, `launch-sync` records, each with `status` and `evidence`. |
| `flows` | Exact flow key from the report; `{status: "supported", evidence: [<record IDs>]}`. No flow may be marked native N/A. |
| `evidence` | Record ID to versioned, linked evidence as described below. |

Statuses are `open`, `supported`, or (only for save/savestate)
`native-not-applicable`. A native N/A needs passing `authoritative` evidence
showing the emulator/core version itself lacks the feature. An unimplemented
Ludo adapter, unsupported conversion, unknown format or failed test stays open.
Mappings use `open` or `resolved`. Unknown statuses/fields, duplicate JSON keys,
excluded/unknown keys, missing references, and evidence for a different variant
are rejected. Evidence IDs may contain letters, digits, `_`, `.`, `/`, `:` and
`-`, not Markdown or whitespace.

Each evidence record contains `kind` (`live`, `automated`, `authoritative`),
`result` (`pass`, `fail`), full `commit`, `os`, nonempty `versions` object,
`procedure`, `subjects` list and nonempty `artifacts` list of HTTPS links.
Subjects are exact check IDs in the report, such as
`save:snes/libretro/snes9x` or `flow:upgrade-rollback`. One recording may list
multiple subjects only when its procedure actually exercised every one.
Links must be durable, reviewed, accessible acceptance artifacts, not an issue
stub or a claim that the test ought to pass. The offline checker validates the
record structure, not the contents or availability of remote links; reviewers
must inspect the linked proof. Do not include credentials, account tokens,
personal paths, copyrighted ROMs, or private server data.

Live Windows checks require `os: "Windows 11 x64"` and the exact target SHA.
Include the Windows build, architecture, Python/Electron, RomM, frontend,
emulator/core and installation versions in `versions`. Linux desktop and
Decky regression records require `os: "Linux"` and the same SHA, including the
distribution/SteamOS, Decky Loader and relevant runtime versions. Authoritative
native-capability/mapping references remain versioned but need not originate
from that integration commit. Automated or failed records never satisfy a live
check. Fixture passes in `test_acceptance.py` are synthetic, not device evidence.
Any linked failed attempt keeps its claim open even when another linked attempt
passed. Keep historical failures in the evidence object; link a reviewed,
successful replacement only after resolving and documenting the failure.

## Required live procedures

Each included row needs a resolved RomM mapping. For each of its 598 launch
variants, record game/member/region identity, effective overrides and save/state
locations, process-active restore rejection, both-device hashes and conflict
handling. Verify numbered/auto/quick slots, compression, thumbnails and actual
format/version compatibility where native support exists. Demonstrate that
shared cards, HDDs or userdata do not transfer unrelated games. Record explicit
incompatibilities rather than treating them as successful transfers.

Global evidence must cover both clean-user installer and portable ZIP installs;
upgrade and rollback with backups, an injected failed write, recovery and
migration/rollback; a two-device upload/download/edit/restore round trip;
external frontend launch/exit synchronization; disconnected launch, queued
changes, reconnect and conflict recovery; RetroBat/ES-DE metadata and media
export preserving user edits; and EmuDeck installation resolution. Include
partial-write rollback, repeat-export/idempotence and backup restoration for
frontend data writes. Record desktop/handheld interaction under F5-01 as part
of the tested installation/launch flows.

The external-launch lifetime policy still requires the F0-03 user decision.
Do not implement a service, tray process or startup policy to make that check
pass. Native games, storefronts, source ports and fantasy consoles are excluded.
Windows hosted CI is automation, not a Windows 11 device or handheld session.
The existing paths/settings and process-lock workflows provide native narrow
contracts; the CI desktop matrix now builds and renders fixture-backed shared UI
on Windows and Linux, and the Decky job builds and typechecks its shell.
No packaged Electron, actual emulator, RomM transfer or Decky Loader observation
is implied by those jobs. F1-06 owns the broader portable engine test runner;
F5-03 owns publication gates and Windows release artifacts.
