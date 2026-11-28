# F0-01 source and baseline evidence

Recorded 2026-11-28 for #2, from the dedicated
`fix/win-2-fork-tracking-baseline` worktree. No other branch/worktree was modified.
Full identities and ordered parents are also in [baseline.json](baseline.json).

## Preserved history

| Source | Exact SHA |
| --- | --- |
| Historical fork dev before beta.33 integration | `2388ed4d56d8d8ff04c6252c7c3d87174a3b8d55` |
| Upstream dev at beta.33 | `01724585ac8e7ba8c17c8e4f030f60ab573716f6` |
| Historical beta.33 merge on `feat/windows-baseline` | `31241658d409fd2a3f669d4edaf1ed68f1d17435` |
| Current fork dev, including merged Windows paths/settings (#252) | `2d6d04444f4dd8e5e9bed88ea29eee8134b75a02` |
| Current upstream dev | `879a0b53270e8c42b1e380770fc02057fd4ae5bf` |
| Current `win/base-20261128` integration base | `6c316a64925ce86b9601eed6c03e7982af39b7a9` |

Local `git show -s --format='%H %P'` confirms the historical beta.33 merge has
the historical fork and beta.33 SHAs as its two ordered parents. That merge
commit is **not** an ancestor of the current base; both its source parents are.
Its identity is retained as an archival observation, not a CI requirement to
fetch a separate historical branch.

The current fork dev merge has ordered parents
`99d4252e40d77f0a3d877c8af67eeecd5accaf9b` (fork/upstream sync) and
`babccc3ffcb266bac20deb6602b0b4bc6c202732` (paths/settings).
The current integration base has ordered parents current fork dev and current
upstream dev. The offline verifier requires both current merge records, ties
their identities/parents to the named sources, and uses
`git merge-base --is-ancestor <sha> HEAD` for every named source and historical
source parent. These requirements are derived, not an independently editable
allowlist. No squash/reset replaces either lineage.

## Assessment against earlier work

`feat/windows-baseline` at `b314fd1462d47ff3f39bb87d2540d0ce29752f65`
already contained policy, baseline evidence, tracking/catalog files, an F0-04
inventory/generator and an F0-03 decision brief. Only the unchanged tracking
receipts/catalog are ported; policy and baseline docs are adapted to today's
base. Inventory completion and the undecided lifecycle remain separate issues.

The current base already contains shared Windows paths/settings, process locks
and their native Windows/Linux workflows. Full lifecycle and portable-runner
work on the other named branches belongs to #10/#11 and is not imported.
F0-01 requires no UI, backend, engine or shell behavior change, nor a new runtime
simulation. Its new automation checks tracking integrity and ancestry, retaining
the existing runtime CI without changing the release workflow.

## First-pass verification and known failures

The results in this section were recorded by the first agent before review.
The second-pass commands and results below supersede them.

Host: macOS 27.2.1 arm64; Python 3.13.16 in this worktree's `.venv`;
pytest 9.2.0; Node 26.13.0; npm 11.20.0; Electron package 42.11.16;
Vite 8.3.4; Playwright 1.62.1. No emulator/frontend installation or live RomM
server was exercised. These versions are not Windows execution evidence.

Dependencies were installed with `python3.13 -m venv .venv`,
`.venv/bin/pip install -e engine`, `.venv/bin/pip install -e 'app[test]'`
and `cd desktop && npm ci`. The local editable packages select this worktree.

The shared unmodified-base log at `_logs/baseline.log` reports 257 backend
passes and the same six failing engine files out of 80. Its `engine rc=0` line
contradicts the failure summary; this change reports the actual runner exit 1,
not that success-shaped wrapper result. Desktop base typecheck/build passed.
The base desktop test rerun finished after the first agent's inspection; the
second agent read its final summary: 116 tests, 0 failures, 0 skips, exit 0.

| Required command | First-pass result |
| --- | --- |
| `cd app && ../.venv/bin/pytest -q` | 257 passed, 0 failed, 143.90 seconds |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | 74 script files passed, 6 failed, exit 1; matches base |
| `cd desktop && npm run typecheck` | Passed |
| `cd desktop && npm run build` | Passed; existing large-chunk warning |
| `cd desktop && PLAYWRIGHT_BROWSERS_PATH=$PWD/../.verification/browsers npm test` | 116 passed, 0 failed/cancelled/skipped, 375.58 seconds; worktree-local Chromium |
| `.venv/bin/python scripts/windows/verify-tracking.py` | Passed: 242 work issues, one epic, six milestones, 577 dependency edges, current merge ancestry |
| `.venv/bin/python -m unittest discover -s scripts/windows -p test_tracking.py -v` | 10 passed, 0 failed |

The first attempt lacked Playwright's Chromium executable, failed render
setup and was stopped because failed hooks retained server handles. Chromium
was then installed and launch-checked under a worktree-local
`PLAYWRIGHT_BROWSERS_PATH`; the full suite was rerun with
`cd desktop && PLAYWRIGHT_BROWSERS_PATH=$PWD/../.verification/browsers npm test`
without changing source. Temporary browser/test files were removed afterward.
Decky/UI were not touched, so no additional Decky build/typecheck was required.

| Pre-existing failing engine file | Observed limitation on macOS |
| --- | --- |
| `test_bios_readiness.py` | Disc region/serial expectations require the Linux Sigil binary |
| `test_dreamcast_sync.py` | Product-number-derived save filenames require Sigil |
| `test_emulator_saves.py` | Live emulator detection assumes Linux process behavior |
| `test_play_sessions.py` | Live-session process detection differs on macOS |
| `test_switch_content.py` | Bundled Linux Sigil does not load on macOS arm64 |
| `test_title_ids.py` | Sigil disc/title extraction unavailable on this host |

No failures were suppressed or turned into passes. Native dependency work and
full portability remain #8/#11; platform compatibility evidence remains #3.
Windows CI jobs are committed but not dispatched/read back in this task.
Real Windows 11 clean-user startup, packaged artifacts, emulator round trips,
Linux desktop and Decky device regressions remain live program evidence, not
F0-01 support claims.

## Second-pass verification

Executed 2026-11-28, with the final public GET read-back at approximately
07:16 UTC. The host and package versions above were confirmed again. Direct
imports resolve `ludo_app` and `romm_sync_engine` to this worktree's `app/` and
`engine/`, not another checkout. Existing `.venv` and `desktop/node_modules`
were reused; no dependency installation was needed.

| Executed command | Fresh result |
| --- | --- |
| `cd app && ../.venv/bin/pytest -q` | PASS: 257 passed, 152.44 seconds |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | FAIL, exit 1: 74/80 files passed; exactly the six baseline failures listed above |
| `cd desktop && npm run typecheck && npm run build && npm test` | PASS: typecheck/build; 116 tests passed, 0 failed/cancelled/skipped, 362.97 seconds; default cached Chromium |
| `.venv/bin/python -m unittest discover -s scripts/windows -p test_tracking.py -v` | PASS: 24 tests, 0 failures/skips; real Git ancestry plus CRLF read-back regression cases |
| `.venv/bin/python scripts/windows/verify-tracking.py` | PASS: 242 issues, one epic, six milestones, 577 acyclic body-graph edges, exact merge parents and derived source ancestry |
| `.venv/bin/python scripts/windows/verify-tracking.py --github-readback` | PASS: Issues enabled; all 242 returned issue titles/links/milestones, epic coverage, six milestones and 577 documented dependency links match. Native GitHub summaries report 0 blockers, not 577 native relationships |
| `ruby -e 'require "yaml"; YAML.load_file(".github/workflows/windows-tracking.yml"); puts "Workflow YAML syntax passed"'` | PASS: workflow YAML syntax |
| `git diff --check` | PASS |

The GET-only read-back does not use credentials, dispatch workflows or modify
GitHub. Separate public GET probes of
`/repos/bayramog/ludo/issues/3/dependencies/blocked_by` and
`/repos/bayramog/ludo/issues/4/dependencies/blocked_by` returned empty arrays;
both issue bodies name #2 as a dependency. Native relationships cannot be
repaired under the no-network-writes restriction, and are not inferred from
the documented graph. The archived catalog and receipts were byte-compared
with `git show b314fd1462d47ff3f39bb87d2540d0ce29752f65:docs/windows/<file>`;
both are unchanged.

No runtime/UI/Decky code changed, so additional Decky checks were not required.
No live Windows, Linux desktop or Decky device evidence was produced. Remote
publication, native CI execution and F0-03 remain unperformed/undecided.

---

# Compatibility baseline evidence (F0-02 / #3)

Automation is not live platform acceptance. A hosted Windows runner is normally
Windows Server, not Windows 11. Browser fixtures exercise the built shared UI
and shell contracts, not an Electron window or Decky running inside Steam.
The RetroBat 8.3.1 manifest is an inventory, never a support claim.

## Reproduce and retain

Use Python 3.11+ with the engine and `app[test]` installed as documented in
CONTRIBUTING.md. On this macOS development host use `.venv/bin/python`
(Python 3.13).

From the repository root, after `cd desktop && npm ci`:

```sh
.venv/bin/python scripts/compat_baseline.py --suite collector --suite app --suite engine --output compat-evidence/python
.venv/bin/python scripts/compat_baseline.py --suite windows-contracts --output compat-evidence/contracts
cd desktop
PLAYWRIGHT_BROWSERS_PATH=$PWD/../.venv/browsers npx playwright install chromium
cd ..
PLAYWRIGHT_BROWSERS_PATH=$PWD/.venv/browsers .venv/bin/python scripts/compat_baseline.py --suite desktop --output compat-evidence/desktop
cd decky_plugin
npx -y pnpm@9 install --frozen-lockfile
cd ..
.venv/bin/python scripts/compat_baseline.py --suite decky --output compat-evidence/decky
```

On Windows use the installed venv's `Scripts/python.exe` instead. Do not run
the complete engine Bash suite on Windows and call its omissions passes: use
#11's `python engine/tests/run.py --native` and reviewed exclusion inventory.
`windows-contracts`
explicitly selects existing path/settings, credential, native process-lock,
backend installation/shutdown and autosync tests, plus a new real desktop
HTTP/backend clean-user startup test. The latter starts on an OS-assigned
loopback port, requests the unconfigured setup RPC, then stops the existing
server/engine normally. It isolates all user roots before importing the shared
backend, supplies no credentials and does not introduce a lifetime policy.

The collector invokes the supported runners with the selected Python; it does
not install Python dependencies, classify unsupported hardware, or change
production code. Decky uses installed pnpm, or `npx -y pnpm@9` when absent.
Each output directory must be new. Reports retain:

- Exact Git commit and dirty flag, UTC start, OS/architecture, Python/installed
  package versions, Node/npm/pnpm, installed Electron/frontend package versions
  and bundled Sigil hashes.
- Each command, working directory, duration, exit code, shell fixture logs and
  separate pytest/unittest cases, Node tests, engine files, custom checks and
  script completions (a bare `ok` is not an invented assertion/case count).
  Engine per-file outcomes come from #11's bounded structural summary, not raw
  credential-bearing child output.
- Individual failed engine filenames. Failed exits, reported failures, skipped
  suites and zero/unrecognized test execution fail the collector gate.
  `engine-files/` retains structural outcomes for every executed file,
  with separate per-file counts and classifications. Missing
  executables/package managers retain a failed log and do not prevent the
  remaining commands from running.
  Native-mode exclusions remain explicit in the report and never count as
  executed passes; a collector result with exclusions is not a complete baseline.

Successful results are labeled `automated-only`; live shell/emulator versions
remain unknown and `live_acceptance` remains `not-performed`. Installed Electron
is not a measurement of a running Electron shell. File exits are not case
counts: empty execution is incomplete, and a script completion without counted
assertions remains a script completion. Full portable runner work remains #11.

Reports never dump the caller environment. Raw logs are for synthetic tests,
not live-account sessions: review them before sharing, and never add tokens,
settings files, ROMs or save payloads to evidence uploads.

## CI boundaries

`ci.yml` retains the complete Linux engine/backend suites and adds retained
baseline artifacts, built-dist desktop tests on Linux and Windows, and Decky
typecheck **and build** on Linux. Linux desktop retains its existing Node 20
runtime; Windows uses Node 26 so Node itself expands the test filename glob
(cmd.exe does not). The render skip guard is preserved by the collector.

`compatibility-baselines.yml` runs the selected native Windows contracts and
clean-user startup on Python 3.11/3.13. Existing `windows-paths.yml` and
`process-locks.yml` remain unchanged. Artifacts include the commit in their
names, upload even on test failure and expire after 14 days; archive required
baseline evidence before expiry. All jobs check out the triggering commit.
Collector regression/startup output is included in the retained Python
artifacts, even when those checks fail. No workflow was dispatched or remotely
verified during this local task.
Release artifacts, versioning and publication gates remain unchanged.

## First-pass local verification snapshot (2026-11-28)

Host: macOS 27.2.1 arm64; Python 3.13.16, pytest 9.2.0; Node 26.13.0,
npm 11.20.0; pnpm 9.15.9 through npx. Both application manifests are
1.0.0-beta.35. Installed desktop packages: Electron 42.11.16, Vite 8.3.4,
React 18.3.1, TypeScript 5.9.3, Playwright 1.62.1. The locally installed
Chromium/Headless Shell is 151.0.7922.34 (Playwright revision 1234).
Decky packages: API 1.1.2, UI 4.7.2, Rollup 4.59.0, TypeScript 5.6.2.
No emulator, live Electron shell, Linux desktop or Steam Deck version was
measured. These checks were performed in the implementation worktree; initial
reports correctly record the base commit with `dirty: true`, not a clean
platform acceptance commit.

| Command | Observed result |
| --- | --- |
| `cd app && ../.venv/bin/pytest -q` | 257 passed. |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | 74/80 files passed; six existing macOS failures below; exit 1. |
| `cd desktop && npm run typecheck && npm run build && npm test` | Typecheck/build passed; 116 tests passed, zero failed/skipped/cancelled. Used worktree-local `PLAYWRIGHT_BROWSERS_PATH` after installing missing Chromium. |
| `cd decky_plugin && npx -y pnpm@9 run typecheck && npx -y pnpm@9 run build` | Both passed. |
| `.venv/bin/python -m unittest discover -s scripts/tests -v` | Eight passed, including real clean-user backend startup. |
| `.venv/bin/python scripts/compat_baseline.py --suite windows-contracts --output .venv/baseline-contracts-final` | 27 path cases, five credential checks, 19 process-lock cases, one mod-import case, 38 backend cases and one startup case passed locally; all `automated-only`. |

Raw logs and machine-readable inventories are retained locally under `.venv/`;
the result handoff names the final source commit and evidence paths.
The first desktop attempt had no installed Chromium and was stopped before a
test total; the corrected run above is the verification, not a hidden skip.

## Second-pass verification (2026-11-28)

The fresh complete collector run used clean source
`2d959f26dcc532b7365e80ea4a8050af094de6e2` (`dirty: false`):

```sh
.venv/bin/python scripts/compat_baseline.py --suite collector --suite engine --suite app --suite desktop --suite decky --suite windows-contracts --output .venv/review-clean-commit
```

All 14 command logs, the inventory/summary and 80 individual engine logs are
retained in that directory. The collector exits **1**, correctly retaining
the six unchanged engine failures. Its other 13 command groups succeed:
257 backend cases, 116 desktop tests with zero skips/failures/cancellations/TODOs,
both desktop and Decky typecheck/build steps, 13 collector/startup regressions,
27 path cases, 19 lock cases, one mod-import case, five credential checks,
38 targeted backend cases and one separately run startup case. Do not add
overlapping suites together as unique test totals. Startup now uses a disposable
profile containing spaces, Unicode and a percent sign, isolates temporary-file
roots too, and confirms that its HTTP endpoint closes after normal shutdown.

The direct required app, engine and desktop commands also ran; their retained
logs are `.venv/review-app.log`, `.venv/review-engine.log` and
`.venv/review-desktop.log`. Decky used the existing installation through
`npx -y pnpm@9`. No dependencies needed installation for this review.

Successful engine-file exits previously concealed these gaps:

| File | Review finding and fresh evidence |
| --- | --- |
| `test_activity_actions.py` | Previously only defined pytest tests: direct execution ran none. Converted the same two behavior tests to standalone unittest; both now run and pass under `tests/run.sh`. |
| `test_save_convert.py` | Prints `skip conversion: sigil without collect/restore`, then `ok`. Now classified **incomplete**, not a pass. |
| `test_sigil_saves.py` | Prints `skip: sigil without collect/restore`. Now classified **incomplete**, not a pass. |

The Bash summary still reports 74 successful exits / 80 files, but retained
evidence distinguishes **72 automated-only files, two incomplete files and six
failed files**. These Sigil skips are pre-existing local limitations, not
evidence of unsupported Windows emulation. Native dependency/portable-fixture
remediation remains #8/#11. A subsequent CI-only correction preserves the
original Linux Node 20 runtime; workflow YAML was parsed locally, not executed
on hosted runners. Documentation changes do not turn these macOS results into
Windows 11, Linux desktop or Decky-in-Steam acceptance.

## Starting-base assessment

Base `6c316a64925ce86b9601eed6c03e7982af39b7a9` merges fork paths/settings
work (#252) with upstream `879a0b5`. It already includes Windows-safe settings
and user roots, native locking and targeted Windows/Linux CI, plus Linux shared
backend/engine tests, built UI tests and Decky typecheck.

Read-only assessment of earlier branches:

| Branch | Reuse decision |
| --- | --- |
| `feat/windows-baseline` | Historical baseline/version and per-failure reporting format; its beta.33 evidence is not evidence for this commit. |
| `feat/windows-paths*` | Current base already contains the merged paths/settings work. |
| `feat/windows-locking`, `fix/upstream-process-locks` | Current base already contains the cross-platform locking contracts. |
| `feat/windows-foundation-ci` | Its narrow Windows matrix is already represented by current paths CI. |
| `feat/windows-portable-tests*` | Full portable runner/classification and fixture repairs belong to #11, not this issue. Not ported. |
| `feat/windows-backend-lifecycle` | Lifecycle implementation belongs to #10; not ported. No #4 policy decision made. |

## Known macOS base failures

The supplied untouched-base log and this worktree both report **74/80 engine
files passing, six failing**. These are observed failures, not Windows or Linux
passes and not evidence of unsupported hardware. Do not suppress them.

| Test file | Failure observed on macOS arm64 | Follow-up |
| --- | --- | --- |
| `test_bios_readiness.py` | Five disc-serial/region expectations fail with bundled Linux Sigil unavailable. | Native dependency evidence (#8); portable fixture classification (#11). |
| `test_dreamcast_sync.py` | Disc product numbers fall back to filenames; expected VMU path is absent. | Native dependency evidence (#8). |
| `test_emulator_saves.py` | A live `eden*` process is not detected; fixture reads Linux `/proc` state. | Process work (#10) and portable fixtures (#11). |
| `test_play_sessions.py` | Three live-session continuation/end expectations fail with Linux process assumptions. | Process work (#10) and portable fixtures (#11). |
| `test_switch_content.py` | Bundled Sigil cannot load on this host. | Native dependency evidence (#8). |
| `test_title_ids.py` | Fourteen Sigil/disc-title and save-name extraction expectations fail. | Native dependency evidence (#8). |

The base log's `engine rc=0` is misleading: its output explicitly lists six
failures. The direct required engine command here returns **1**. The collector
also treats reported failed files as failures even if a wrapper reports zero.
Existing pytest fixture-scope, Vite config/chunk-size and Decky circular-import
warnings are not hidden or treated as new regressions.

Native games, storefronts, source ports and fantasy consoles are out of scope.
Unknown emulator capabilities stay open; a missing fixture or mocked process
does not prove that hardware or an emulator is unsupported.

## Live evidence still required

Retain Windows 11 x64 clean-user Electron startup and Linux desktop/Decky
regression logs against the **same exact commit**. Include OS build/edition,
CPU/architecture, GPU/driver, interpreter and Electron versions, SteamOS/Steam/
Decky Loader version, frontend (RetroBat/ES-DE/EmuDeck) version and every
actually tested emulator/core version and binary hash. Keep explicit test
counts, command lines, artifact hashes, failed/skipped cases and logs.

Use disposable library/save data and record backup hashes, forced failed-write
recovery, legacy settings migration and rollback to a backup; existing automated
settings tests are fixture evidence only. Record what the native filesystem and
packaged runtime actually did. Do not upload credentials or copyrighted payloads.
No emulator/frontend installation was available for live version measurement.
See [the acceptance ledger](status/F0-02.md).
