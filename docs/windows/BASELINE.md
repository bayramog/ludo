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
upstream dev. The offline verifier checks both current merges and uses
`git merge-base --is-ancestor <sha> HEAD` to require the original fork, beta.33,
current fork/upstream and current baseline histories. No squash/reset replaces
either lineage.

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

## Local verification and known failures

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
not that success-shaped wrapper result. Desktop base typecheck/build passed;
the base desktop test summary was not yet available when inspected.

| Required command | Current result |
| --- | --- |
| `cd app && ../.venv/bin/pytest -q` | 257 passed, 0 failed, 143.90 seconds |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | 74 script files passed, 6 failed, exit 1; matches base |
| `cd desktop && npm run typecheck` | Passed |
| `cd desktop && npm run build` | Passed; existing large-chunk warning |
| `cd desktop && npm test` | 116 passed, 0 failed/cancelled/skipped, 375.58 seconds; worktree-local Chromium |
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
