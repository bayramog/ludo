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
*can do* (`host.capabilities.selfUpdate`, `.exit`, `.shortcutTile`,
`.toastPlacement`).

Steam's library-tile machinery and its gamepad-focus internals sit behind their
own seams in that contract (`HostLauncher`, `HostFocus`) rather than being
flattened into capability flags: both are cohesive, undocumented and
version-fragile, and each belongs in one adapter.

The same rule holds on the Python side. Both shells construct the same
`LudoBackend`; **neither imports the other**. The handful of facts that genuinely
differ — the running version, which release asset the updater pulls, where
downloads may land — are passed in as a `HostProfile` (`app/ludo_app/host.py`)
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

```bash
cd app     && ../.venv/bin/pytest -q
cd engine  && PATH=$PWD/../.venv/bin:$PATH tests/run.sh
cd desktop && npm ci && npm run typecheck && npm run build && npm test
cd decky_plugin && pnpm install --frozen-lockfile && pnpm run typecheck && pnpm run build
```

Three things to know:

- **The engine tests are not pytest.** Each file is a standalone script with its
  own `check()` harness, so `pytest engine/tests/` collects nothing and exits 0 —
  a green run that tested absolutely nothing. `tests/run.sh` is the supported way
  in; it also builds `engine/.venv-tests` on demand if no interpreter on the
  machine has the dependencies.
- **`routes.render.test.mjs` needs `npm run build` first.** It deliberately drives
  `dist/`, because `dist/` is what ships, and it skips itself loudly if Playwright
  or the build is missing.
- **A typecheck is not a test.** `npm run typecheck` in either shell catches
  plenty, but the render walk exists because a reply whose shape drifted, or an
  asset that stopped being packaged, shows up as a page that draws a header and
  nothing else — which a build and a typecheck both pass through happily.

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

One tag identifies the Decky ZIP, both Linux AppImages, and Windows x64 installer
and portable ZIP, always at the same version. Publication is blocked while a
required platform or its tests cannot build. [RELEASING.md](RELEASING.md) describes
the gates, rehearsal and recovery procedure.

## Windows contributions

Windows 11 x64 is the device target; `windows-2022` CI is Windows Server evidence,
not Windows 11 acceptance. Use Git, Python 3.13 and Node.js 22+ for development:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install -e engine
.\.venv\Scripts\python -m pip install -e "app[test]"
.\.venv\Scripts\python -m pytest -q app
cd desktop
npm ci
npm run typecheck
npm run build
npx playwright install chromium
npm test
```

The full native engine/backend entry points (`engine/tests/run.py --native` and
`scripts/test_backend.py --native`) belong to F1-06 and are not yet on this base.
Do not substitute pytest for the engine runner or silently skip Windows tests.
The release job requires those entry points and F1-05's `npm run dist:win`;
until those dependencies land, Windows publication is intentionally blocked.
Packaging prerequisites, embedded runtime, per-user NSIS configuration, portable
layout and generated provenance must be supplied/documented by F1-05. End users
must not need Python, Node or Git; that is still a device acceptance requirement,
not an achieved property of this checkout.

Keep platform differences in the shared shell/HostProfile contracts above.
Document generated binaries with their generator, pinned inputs, licenses and
checksums; do not hand-edit them. Attach the commit, OS/runtime/emulator versions,
exact automated results and device evidence. For data changes, include backup,
failed-write recovery and migration/rollback evidence without credentials.

The RetroBat manifest is an inventory, not a support claim. Native games,
storefronts, source ports and fantasy consoles are excluded. No background,
tray or service lifetime policy is authorized before the F0-03 decision.
See [F5-03 status](docs/windows/status/F5-03.md) for current release limitations.
