# Contributing to Ludo

## The shape of the thing

Ludo is one application that runs in two places. The interface, the backend and
the sync engine are each written **once**; what differs between a Steam Deck and
a PC is only the *shell* hosting them — how the UI reaches the screen, and how it
talks to the backend.

| Directory | What lives there |
| --- | --- |
| `ui/` | The interface, plus `host/contract.ts` — the interface it needs *from* its shell. |
| `app/` | `LudoBackend`: every RPC the UI can call. |
| `engine/` | `romm_sync_engine` — the sync machinery. Not Ludo-specific; shared with RomM RetroArch Sync. |
| `desktop/` | The PC shell: an Electron window over the backend on localhost. |
| `decky_plugin/` | The Deck shell: a Decky Loader plugin, with Steam library-tile and overlay integration. |
| `scripts/` | Release automation, the `libsigil` build, an Eden diagnostic. |

### The seam

`ui/host/contract.ts` is what the app requires of its shell. `desktop/src/host/`
and `decky_plugin/src/host/` each implement it, and both builds resolve the
`@ludo/host` specifier to their own adapter. Nothing in `ui/app/` imports
`@decky/*`, and nothing branches on which shell it is in — it asks what the shell
*can do* (`host.capabilities.updateStrategies`, `.exit`, `.shortcutTile`,
`.toastPlacement`).

Steam's library-tile machinery and its gamepad-focus internals sit behind their
own seams in that contract (`HostLauncher`, `HostFocus`) rather than being
flattened into capability flags: both are cohesive, undocumented and
version-fragile, and each belongs in one adapter.

The same rule holds on the Python side. Both shells construct the same
`LudoBackend`; **neither imports the other**. The handful of facts that genuinely
differ — the running version, which release asset the updater pulls, where
downloads may land, the release repository and update strategy — are passed in
as a `HostProfile` (`app/ludo_app/host.py`)
rather than read from the environment or patched onto module globals. Decky's
`callable` IPC and the desktop's `POST /api/<method>` are two transports over
that one class.

## Setting up

Python 3.11+ (use 3.13 for Windows work), Node.js 22+, and `pnpm` 10 for
the Deck plugin's current CI build. Do not use Python 3.15 for this program.

```bash
python3 -m venv .venv
.venv/bin/pip install -e engine          # not on PyPI, so install it first
.venv/bin/pip install -e 'app[test]'     # the editable engine above satisfies it
```

Then whichever shell you're working in — `desktop/` and `decky_plugin/` each have
a README covering dev servers, hot reload and packaging.

Neither shell has a pip install step at runtime, so each reaches the Python
packages through a dev symlink that its build script dereferences:
`decky_plugin/py_modules/ludo_app` → `app/ludo_app`, resolved by `cp -rL` in
`decky-build.sh`. The AppImage pip-installs instead, in
`desktop/tools/prepare-runtime.sh`. `ui/README.md` documents the equivalent
TypeScript symlinks, which have a sharp edge worth reading before you add a
dependency.

## Tests

On native Windows, use the installed interpreter directly (no Bash bootstrap):

```powershell
python engine/tests/run.py --native
python scripts/test_backend.py --native
```

The Windows/Linux CI matrix uses Python 3.11 and 3.13. The inventory and every
platform exclusion/remediation are in `scripts/test-platforms.json`; unclassified
files, zero-test runs and unexpected skips fail. See
[`docs/windows/TESTING.md`](docs/windows/TESTING.md) for isolation and evidence.

```bash
cd app     && pytest          # backend surface and the host-profile seam
cd engine  && python tests/run.py  # or tests/run.sh for dependency bootstrap    # the sync engine
cd desktop && npm test        # the host contract, and every route rendered
```

Three things to know:

- **The engine tests are not pytest.** Most files are standalone scripts with their
  own `check()` harness; a few use unittest. Pytest collection does not exercise
  the full engine suite. `python engine/tests/run.py` runs the actual scripts
  with that interpreter, from the engine directory, in isolated user profiles.
  It rejects empty selections, silent no-ops and unexpected skips.
  `tests/run.sh` keeps its interpreter selection and builds `engine/.venv-tests`
  on demand only if no usable interpreter is available. It applies `--native`:
  Linux runs everything; macOS explicitly excludes two unavailable Sigil
  integration files. Omit `--native` with the Python entrypoint to probe all files.
  Direct Python execution never installs dependencies. See [the test coverage contract](docs/windows/TESTING.md)
  for filters, platform exclusions and failure evidence.
- **`routes.render.test.mjs` needs `npm run build` first.** It deliberately drives
  `dist/`, because `dist/` is what ships, and it skips itself loudly if Playwright
  or the build is missing.
- **A typecheck is not a test.** `npm run typecheck` in either shell catches
  plenty, but the render walk exists because a reply whose shape drifted, or an
  asset that stopped being packaged, shows up as a page that draws a header and
  nothing else — which a build and a typecheck both pass through happily.

For Windows/Linux compatibility baselines, see
[docs/windows/BASELINE.md](docs/windows/BASELINE.md). Its collector retains exact
commit/runtime identities, structured per-file engine evidence and shell logs,
with distinct test counts, without treating
hosted runners or browser fixtures as live Windows 11/Steam Deck acceptance.

## Conventions

- **Commits** follow Conventional Commits with a scope naming the area:
  `fix(desktop): …`, `feat(sync): …`, `docs: …`.
- **Both shells stay in step.** A change to `ui/app/` or `app/` reaches the Deck
  and the PC alike; if a change only makes sense in one, it probably belongs in
  that shell's adapter rather than behind a branch in shared code.
- **Generated files are committed, and documented where they're generated** —
  `desktop/src/host/glyphs.tsx` from `tools/gen-glyphs.mjs`,
  `engine/romm_sync_engine/bin/libsigil.so` from `scripts/build_sigil.sh`. Refresh
  them with their tool, never by hand.

## Releasing

One tag builds both artifacts, always at the same version. That is enforced
rather than agreed, and [RELEASING.md](RELEASING.md) explains why.

## Windows fork program

The Windows 11 x64 target is not a runtime support announcement. Follow the
[fork support and evidence policy](docs/windows/README.md) for scope, deferred
lifetime decisions, acceptance records and baseline verification. Existing
Linux desktop and Decky contracts remain in force.
