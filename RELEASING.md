# Releasing Ludo

The fork's Windows 11 x64 artifacts remain preparatory until the
[support and evidence policy](docs/windows/README.md) gates are satisfied.
Pinned native dependency integrity and redistribution requirements are in
[native-deps.md](docs/windows/native-deps.md); packaging is not device acceptance.

One release carries **five** artifacts, built from the same tag:

| Front-end | Asset | Consumed by |
|---|---|---|
| Decky plugin (x86_64 and aarch64) | `Ludo-v<version>-decky.zip` | Decky Loader's `install_plugin` |
| Desktop, x86_64 | `Ludo-v<version>-x86_64.AppImage` | `apply_appimage_update` in `app/ludo_app/backend.py` |
| Desktop, aarch64 | `Ludo-v<version>-aarch64.AppImage` | `apply_appimage_update` in `app/ludo_app/backend.py` |
| Windows desktop, x64 | `Ludo-v<version>-win-x64-setup.exe` | Per-user NSIS, verified installer handoff |
| Windows desktop, x64 | `Ludo-v<version>-win-x64-portable.zip` | Extract and run `Ludo.exe`, manual replacement |

The Decky zip serves both architectures: compiled dependencies are vendored once
per arch under `py_modules/_native/`. The AppImage is built once per arch, each on
a native runner. A machine picks its AppImage by suffix, and neither suffix ends
with the other.

Windows artifacts share the staged embedded-Python runtime and version, but are
packed separately with hashed `nsis`/`portable` update distribution markers. CI builds
them on Windows x64, exercises the actual ZIP and NSIS installer, and requires
both before publication. Hosted Windows Server checks are not Windows 11 live
acceptance. Native Sigil/NSZ acceptance under F1-04 remains open; see
[F1-05 status](docs/windows/status/F1-05.md). The Windows shell deliberately
does not advertise the Linux AppImage self-updater. F5-02 selects the Windows
installer handoff or manual ZIP strategy; a missing marker disables automatic
updates. [Windows packaging](docs/windows/PACKAGING.md) specifies
the runtime pins, licenses, writable data paths and manual migration/rollback.

**They are never released separately, and never at different versions.** There
is no such thing as an AppImage-only or Decky-only release, and no such thing as
"desktop is on 1.0.1 while Decky is on 1.0.0". They are one product built from
one tag: both front-ends use the same `LudoBackend` and sync engine, so a
version number identifies one set of shared code. A fix that only visibly affects
one front-end still ships to both.

This is enforced, not just agreed:

* `scripts/release.sh` bumps both `package.json` files in a single commit — there
  is no supported way to bump one.
* CI fails the build if either version disagrees with the tag.
* Release CI runs required tests against the exact tag commit, not an earlier
  branch's green result, and requires all platform builds.
* `scripts/release_contract.py` rejects missing/extra/wrong-version assets,
  undersized files, bad ZIP CRCs, wrong AppImage architecture/format and invalid
  PE installers and non-x64 or unsafe Windows ZIP layouts. It checks the embedded
  Decky version; native builds check packaged AppImage/Windows versions. It writes
  source commit, version, sizes and SHA-256 provenance in `release-manifest.json`
  and `SHA256SUMS`.
* CI stages a draft, downloads and checks every asset before making it public.
  An upload failure leaves a visible-to-maintainers draft, not a partial public
  release. Existing releases (including drafts) are never overwritten.
* Runs are serialized across versions, and the remote tag's commit is checked
  again before staging and public exposure.
* Post-publication verification downloads all five product assets anonymously,
  checks their sizes/SHA-256, and checks the shipping selector for every suffix.
  A failed check is a failed release run, not a warning.

---

## The short version

```bash
scripts/release.sh --check          # pre-flight, changes nothing
scripts/release.sh 1.0.0-beta.8     # bump both package.json, commit, tag, push
gh run watch $(gh run list --workflow=release.yml --limit 1 --json databaseId -q '.[0].databaseId')
scripts/verify-release.sh 1.0.0-beta.8
```

Everything after the tag push is CI ([release.yml](.github/workflows/release.yml)).
Workflow dispatch uses its explicit existing `tag`, not the dispatch branch name.
It defaults to a **non-publishing rehearsal**; only `publish: true` or a tag push
enables publication. A `-` in the version marks the prerelease channel.

## Non-publishing rehearsal

For an offline fixture rehearsal, run:

```bash
.venv/bin/python -m pytest -q app/tests/test_release_contract.py
.venv/bin/python scripts/release_contract.py --tag v<version> \
  --assets <artifact-directory> --commit "$(git rev-parse HEAD)"
```

The second command requires all five actual assets. It changes only the two
provenance files in the artifact directory, not Git tags, settings or a release.
Fixtures test missing platforms, malformed artifacts, version mismatch and
withdrawal restoring the previous shipping-selector candidate. Synthetic PE/ZIP
fixtures are **not** installable Windows evidence.

For real artifacts, dispatch `release.yml` with an existing immutable tag and
`publish: false`. Rehearsals may rebuild an already released or older tag;
only publication refuses existing releases and non-increasing versions.
Download `verified-release`, check `SHA256SUMS`, inspect the
manifest's commit/version and retain the run URL and native test results.
Do not create a production release to test rollback. On disposable Windows 11
x64, back up settings/ROM/save roots, install/unzip the previous and candidate
builds offline, exercise smoke sync and restore the previous binaries/data.
Record hashes, OS/runtime/emulator versions, Unicode/read-only/relocation cases,
failed writes and recovery. No such live evidence was produced on this macOS host.

The Windows job also requires installer and portable executable product versions
to match the tag, a portable x64 PE, and a matching packaged `app.asar` version.
Those native checks have not run on this macOS integration host. Header/filename
checks alone do not prove license/provenance completeness, bundled DLL imports,
installer behavior or device rollback. F1-05/F5-02 must supply that evidence.
`scripts/verify-release.sh <version>` defaults to the shipping backend's release
source. `RELEASE_REPOSITORY=bayramog/ludo` explicitly targets the fork for an
anonymous read-only check. Its tool-only source override is not a substitute
for a packaged build's explicit shipping release source and update strategy.

---

## The four rules that actually matter

**1. The tag is the source of truth, and both `package.json` files must agree.**
`decky_plugin/package.json` and `desktop/package.json` are separate files with
independent version fields; the desktop backend reads its own
(`desktop/backend/server.py`), the plugin reads the plugin's. CI fails the build
if either disagrees with the tag. `scripts/release.sh` bumps both together so
they cannot drift.

**2. Versions must only ever go up — the updater picks the semver *maximum*, not
the newest by date.** `select_release` explicitly sorts by parsed semver because
GitHub's release order is roughly lexicographic. Publishing a version that does
not exceed the highest already-published one produces a release nobody is ever
offered. The release script refuses to do this. (This is also why the repo still
has old local `v1.7.0-beta.*` tags with no GitHub releases behind them — they are
inert precisely because no release carries them. Never publish a release for one.)

**3. Never re-tag or re-upload over a published version.** Users who already
updated are on the old bits with the new version number, and they will never be
offered a fix at that version. Roll forward with a new patch/beta instead.

**4. Prerelease flag is the channel.** Stable users get the newest
non-prerelease release; beta users get the newest of either. CI derives the flag
from the version string (a `-` means prerelease), so this only breaks if a
release is published by hand.

---

## AppImage-specific concerns

The AppImage updater path is `download_update` → `apply_update` (dispatching
`apply_appimage_update`) →
`romm:restart` (in [electron/main.cjs](desktop/electron/main.cjs)). Things worth
knowing when changing anything near it:

* **The AppImage names are a contract.** The updater matches the asset by
  suffix: `-x86_64.AppImage` or `-aarch64.AppImage`, from the bundled Python's
  architecture (`DESKTOP_HOST` in `desktop/backend/server.py`). The x86_64 name
  is `artifactName` in `desktop/package.json`; the aarch64 one is set in
  `desktop/tools/dist-appimage.sh`. `SUFFIXES` in the release checker lists both.
  Renaming an artifact without changing all of these makes every future release
  invisible to existing installs on that arch — which cannot be fixed by a later
  release, since old clients look for the old name.
* **Each AppImage is built on its own architecture.** `prepare-runtime.sh`
  installs into the bundled interpreter and imports the backend with it, so it
  cannot cross-build. CI builds aarch64 on `ubuntu-24.04-arm`. Before swapping,
  `apply_appimage_update` also checks the download's ELF architecture, so a
  wrong-arch file can't replace a working install.
* **The update is a `rename` over the running file, not a write into it.** So
  the image must live somewhere the user can write. `apply_appimage_update`
  reports this rather than failing obscurely, but it is why the recommended
  install location is `~/Applications`.
  The previous executable is retained as `<AppImage>.previous`; the staged
  replacement and backup require additional free space. Failed staging or a
  failed swap leaves the installed executable intact.
* **The runtime is downloaded at build time.** `tools/prepare-runtime.sh` pins a
  python-build-standalone release and installs the engine into it. Bumping that
  pin changes the interpreter every user gets on their next update — treat it as
  a release-worthy change, not a build detail.
* **Size is the cheap smoke test.** A healthy image is ~150 MiB (~158 MB); CI's
  >1 MB floor only catches catastrophic failures. If an image comes out
  dramatically smaller, the runtime almost certainly failed to bundle. If it
  comes out bigger, check `desktop/package.json`: everything under
  `dependencies` is copied into the image whole, and the renderer needs none of
  it (Vite bundles what it uses). That is how beta.6 grew 22 MiB from pdf.js.

---

## Before tagging

Blocking (release CI repeats these at the immutable source commit):

* `cd app && ../.venv/bin/pytest -q`
* `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh`
* `cd desktop && npm run typecheck && npm run build && npm test`
* `cd decky_plugin && pnpm run typecheck && pnpm run build`
* Native Windows tests and installer/ZIP build in `release.yml`; missing
  dependency entry points are failures, not skips.
* `scripts/release.sh --check` — clean tree, in sync with the remote, `gh`
  authenticated. This is a remote preflight, **not** an offline rehearsal.

Worth doing for anything touching sync, launching, or the updater — the
automated fixtures cannot exercise a running packaged executable:

* `cd desktop && npm run dist`, then run `desktop/release/Ludo-v*.AppImage` and
  exercise the changed path.
* Exercise AppImage update/restart on Linux using rehearsal artifacts and a
  controlled test release source, not a production beta just for testing.
  Offline fixtures cannot prove rename-over-running-file and restart behavior.
* Record Windows install/manual replacement/rollback on Windows 11 x64;
  never route Windows binaries through the AppImage updater.

## Fork provenance and Windows update strategies

Shipped fork profiles select **bayramog/ludo**, never rommapp/ludo, through
`HostProfile.release_repository`. There is no upstream fallback. The asset
suffix cannot be overridden by an RPC caller, and a download must match the
offer from this running build. Both public and authenticated asset URLs are
checked against the selected repository before an offer is exposed.
`verify-release.sh` defaults to the fork; `LUDO_RELEASE_REPOSITORY=owner/repo`
can explicitly change the verification target, not a shipped install's source.
Release CI verifies its own `github.repository` and checks URL provenance.

The backend returns the selected strategy and source to Settings; the shell's
`capabilities.updateStrategies` limits dispatch. Settings calls `apply_update`,
not the AppImage-specific RPC. Linux keeps AppImage replacement/restart and
Decky keeps Loader installation (or its existing manual ZIP fallback).

Windows artifact names reserved for #15:

| Distribution | Required asset | Strategy |
| --- | --- | --- |
| Per-user NSIS | `Ludo-v<version>-win-x64-setup.exe` | `windows-installer` |
| Portable ZIP | `Ludo-v<version>-win-x64-portable.zip` | `manual` |

**These are packaging contracts, not artifacts produced by this branch.** #15
must bundle the same version in `desktop/package.json` and generate
`desktop/update-distribution.json` inside the packaged `resources/app-src`
mirror, separately for each artifact. Its complete content is:

```json
{"version": "<same package/tag version>", "distribution": "nsis"}
```

Use `"portable"` for the ZIP. Generate this build-only metadata from the
package version; do not commit a machine-specific marker into the source tree.
For example, after the runtime mirror exists, from the repository root:

```bash
.venv/bin/python -c 'import json,pathlib; p=pathlib.Path("desktop"); v=json.loads((p/"package.json").read_text())["version"]; (p/"runtime/app-src/desktop/update-distribution.json").write_text(json.dumps({"version":v,"distribution":"nsis"})+"\n",encoding="utf-8")'
```

Repeat with `"portable"` in the separate ZIP staging directory. Missing
metadata, unsupported OS/architecture, or unrecognised packaging disables
automatic updates; malformed or mismatched metadata fails startup explicitly.
Never infer portable versus installed from the executable's directory.

Installer offers require GitHub's `sha256:` asset digest. Downloads are staged,
hash-checked and checked for a PE bootstrap (NSIS may use an x86 bootstrap for
its x64 payload). Before handoff, the hash is rechecked, owned sync is stopped,
and existing auto-sync/install process locks are acquired for every profile.
Still-draining workers or another active instance prevent handoff; bounded
sync shutdown alone is not proof that writers have stopped. Machine/profile
settings are then copied to
`<machine state>/updates/backups/backup-*/state`, with a separate
`provenance.json` recording source, old/target versions and hash. Failed backup
prevents installer launch; failed launch leaves the state and running version
unchanged and reports that Ludo must be restarted. The installer starts
interactively, without a shell command or silent/uninstall flags. The UI asks
the user to close Ludo; **handoff is not installation success**. Confirm the
new version after relaunch. No updater service, tray or background lifetime
policy is introduced.

The installer hash is checked again after backup. AppImage application
serializes against download publication and verifies the staged replacement,
not just its source. Both strategies retain pending handoff state until
relaunch, including across UI reloads, and reject another download/application.
Snapshots exclude the root updates directory, known sync/install lock files
and actual sockets, not arbitrary user files ending in `.lock` or `.sock`.

Portable ZIPs are never applied or auto-downloaded by Ludo. Close Ludo, back up
the machine state and external saves/states, download only the fork's matching
ZIP, verify its published hash, extract into a new directory and retain the old
directory. Data stays at the existing per-user/legacy state root, independent
of the executable. Never overwrite or relocate credentials between devices.

For rollback, close Ludo and every emulator first, preserve the current state
as a second backup, reinstall/extract the previous **fork** version, and restore
the matching snapshot's `state` contents to the same machine root only if a
schema change requires it. Do not replace user ROM/save directories. This
change performs no data-schema migration; future migrations must supply their
own tested rollback contract. Settings snapshots do not back up external ROMs,
saves or savestates. NSIS upgrade/uninstall retention and genuine executable
replacement remain #15 and live Windows acceptance gates.

Offline provenance, version transitions, tampered/invalid artifacts, failed
backup/launch and rollback fixtures run in `app/tests/test_update_strategies.py`.
The real built Settings dispatch runs in
the `update strategies` suite in `desktop/tests/routes.render.test.mjs`.
`update-strategies.yml` schedules both on Windows and Linux; a scheduled job is
not evidence of a completed Windows run. See
[F5-02 status](docs/windows/status/F5-02.md) for outstanding live evidence.

---

## Release notes

CI publishes with GitHub's generated notes (a list of PRs, which is empty or
dependabot-only for most betas). Replace them once the release is up:

```bash
gh release edit v1.0.0-beta.8 --notes-file notes.md
```

The notes are read by users, in the in-app update panel as well as on GitHub,
so they say what changed for them, not how. Keep them very short: one plain
sentence per item, usually under ten words, no internals. The shape:

```markdown
## Highlights

* <The feature, in one short sentence.>

## Fixes

* <What works now, in one short sentence.>

**Full Changelog**: https://github.com/rommapp/ludo/compare/v<previous>...v<this>
```

- **Highlights** are only the headline features, usually one or two. A
  release with none leaves the section out.
- Name the emulator, never the console or platform: "Eden", not "Switch".
- Credit outside contributions at the end of the line: "(thanks
  @<user>)". Maintainers' own work is not credited.
- No bold titles and no "What's Changed" section. A change too small for
  Highlights is either a fix or not worth a line.
- Group related changes into one line rather than a line each, e.g.
  "Firmware detection, mod toggles and gamepad focus fixes."
- Say what a feature does, not how to operate it: no button names or
  controls ("L1/R1 to browse"). The app shows its own button hints.
- Name what the user gains, not what the screen looks like. "Your reading
  position saved" stays; "a row of dots to jump between shots" does not. If
  "redesigned" already covers it, stop there.
- Don't mention controller or keyboard-and-mouse support. Every feature has
  it; saying so for one implies the others lack it.
- Leave out cosmetic touches (a list that now folds away, a moved button).
  If it doesn't change what a user can do or fix something they hit, it
  isn't worth a line.
- Drop any section with nothing in it.
- End a line with its issue number, e.g. "(#36)", when it fixes or answers a
  GitHub issue. GitHub links it, and the reporter can see their fix shipped.
- Never repeat an earlier release's notes. Each release lists only its own
  changes; the update panel shows every release a user skipped.
- For a platform on the desktop only (or the Deck only), start the line with
  "Desktop:" or "Deck:".

The last few betas (v1.0.0-beta.18 to beta.21) are the reference. For example,
beta.19:

```markdown
## Highlights

* Emulator Cores page now lists standalone emulators, such as Eden.

## Fixes

* Firmware detection, mod toggles and gamepad focus fixes.
* No more duplicate Ludo tile when the plugin and desktop app are both installed.
```

---

## When something goes wrong

**CI failed before publication.** Keep the tag immutable. If no draft exists,
retry infrastructure failures against that same commit. A code fix requires a
new version/tag. If staging left a draft, inspect the failed run and its assets;
remove only the failed draft before a same-commit retry, never overwrite assets
or move the tag. There is no automatic cleanup that could erase evidence.

**A bad release was published.** Withdraw the release (delete the release record
or return it to draft), **preserving its tag**. Verify all five assets of the
previous complete release. This stops new offers; it does not downgrade users
already on the bad version. Recover their backed-up data and previous binaries
using the documented platform procedure, then roll forward with a higher
patch/beta. Never re-upload, retag, or use `--cleanup-tag` on a published version.

**Post-publication checks failed.** The release run is red; investigate anonymous
visibility and the verified manifest immediately. Withdraw an incomplete or
invalid release rather than silently accepting a partial platform release.

**A user reports "no update available".** Run
`scripts/verify-release.sh <version>`. It resolves every asset through the
shipping `select_release`, so it distinguishes "the release is unreachable" from
"this client is already current".
