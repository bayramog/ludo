# Windows integration policy

Windows 11 x64 is a **target, not a supported runtime claim**. The fork program
is tracked by [epic #244](https://github.com/bayramog/ludo/issues/244). Linux
desktop and Decky remain supported; this program must preserve both.

## Scope and decision gates

The target artifacts are a per-user installer and a portable ZIP. Included work
is hardware emulation through RetroBat, ROM/save/savestate synchronization,
RomM-to-frontend metadata/media export preserving user edits, standalone and
portable ES-DE, and EmuDeck-managed installations. Native games, storefronts,
source ports and fantasy consoles are excluded.

The pinned [RetroBat 8.3.1 manifest][manifest] is an inventory, not evidence that
any emulator/core works. Unknown RomM mappings and native save/state capability
remain unknown until versioned sources and individual runtime evidence establish
them. Freezing and validating that inventory belongs to #5 (F0-04); the earlier
`feat/windows-baseline` inventory is not imported as a support claim here.

Background lifetime is deliberately undecided in #4 (F0-03). Do not add a tray,
service, startup registration or persistent session policy before the user
decision. Source/process preparation does not authorize that decision.

## Tracking and evidence

The six phases are F0 foundations, F1 Windows foundations, F2 installation
adapters, F3 saves/states, F4 frontend export, and F5 release acceptance.
The archived [issue catalog](issue-catalog.json) specifies 242 work issues,
milestone assignments and dependencies. [tracking.json](tracking.json) contains
their fork URLs, the epic and six milestone URLs.

These files are ported unchanged from `feat/windows-baseline` at
`b314fd1462d47ff3f39bb87d2540d0ce29752f65`, whose November 15 record says issue
titles/bodies/milestones were read back after publication. They are historical
receipts, not a fresh GitHub read. In particular, the receipt maps phase IDs to
milestones; it does not independently contain each issue's returned milestone.
The catalog records the intended assignments. Current remote state and native
GitHub dependency relationships still require read-back; offline checks cannot
establish either. No GitHub operation was performed for this change.

Run from the repository root:

```bash
.venv/bin/python scripts/windows/verify-tracking.py
.venv/bin/python -m unittest discover -s scripts/windows -p test_tracking.py -v
```

The standard-library verifier checks complete receipt coverage, fork-only issue
and milestone links, dependency/body consistency, acyclicity, exact merge
parents and preserved ancestry. `windows-tracking.yml` runs these same checks
with full Git history on Ubuntu and Windows. It does not run a GitHub API check
or certify Windows desktop support. The existing `windows-paths.yml` and
`process-locks.yml` retain their native Windows/Linux Python 3.11/3.13 contracts;
full portable suites belong to #11, not F0-01.

[BASELINE.md](BASELINE.md) records the current source identity and failures.
[status/F0-01.md](status/F0-01.md) records each acceptance item and remaining
live evidence.

## Contribution and release requirements

Follow [CONTRIBUTING.md](../../CONTRIBUTING.md): scoped Conventional Commits,
one shared UI/backend/engine and shell adapters implementing the existing
contracts. Never make shared code import the other shell. Generate shipped
artifacts with their documented tools, not by hand.

Each issue uses a scoped branch and fork PR using the repository PR template.
Record the exact commit, OS, Python/Node/Electron/frontend/emulator versions,
commands and pass/fail/skip counts. A typecheck or mock is not a runtime test;
UI changes require the built-dist render suite with no silent skips. Retain
Linux/Decky regressions and distinguish known baseline failures from regressions.
Data writes require backup, failed-write recovery and migration/rollback
evidence. Close issues only after acceptance, not merely a merge.

[RELEASING.md](../../RELEASING.md) remains the release contract: one version/tag,
both package versions aligned, every existing Decky/AppImage artifact present,
and updater resolution verified. There is no Windows release artifact in that
contract today. Windows packaging (#15), fork update separation (#149) and
release gates (#242) must be evidenced before publishing or advertising Windows
support; this preparation changes no artifact names, updater behavior or
release workflow.

[manifest]: https://github.com/RetroBat-Official/retrobat/blob/8.3.1/system/templates/emulationstation/es_systems.cfg
