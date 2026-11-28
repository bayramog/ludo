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
the complete engine Bash suite on Windows and call its omissions passes: the
portable full-suite runner/fixture work belongs to #11. `windows-contracts`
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
- Each command, working directory, duration, exit code, raw fixture log and
  separate pytest/unittest cases, Node tests, engine files, custom checks and
  script completions (a bare `ok` is not an invented assertion/case count).
- Individual failed engine filenames. Failed exits, reported failures, skipped
  suites and zero/unrecognized test execution fail the collector gate.
  `engine-files/` retains output even from files the Bash runner reports as
  successful, with separate per-file counts and classifications. Missing
  executables/package managers retain a failed log and do not prevent the
  remaining commands from running.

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
