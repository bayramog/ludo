# RetroArch core evidence: #20 through #44

**Automated contracts only; no Windows support acceptance.** Researched
2026-11-28 on macOS with Python 3.13.16. No emulator binary, commercial
ROM, Windows device, RomM instance or compatible Linux transfer was used.
The first pass lacked `integration.result.md`. The second pass read that report
and merged integration commit `1dddcd499ccdaca13fd20c63c0a273b09cdebaff`;
the merge retains this batch's resolver and imports the integration-owned
locked `save_adapters.replace_artifacts` instead of duplicating its writer.

## Sources and pin boundaries

- [RetroBat 8.3.1 manifest](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/es_systems.cfg):
  checked against the retained, hashed `sources/es_systems-8.3.1.cfg`.
  This proves inventory membership, not RomM platform/file IDs or core support.
- [8.3.1 RetroArch template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/retroarch/retroarch.cfg):
  `savefile_directory=:\saves`, `savestate_directory=""`, save core sorting on,
  state sorting off, automatic overrides on, `rgui_config_directory=:\config`,
  state compression and thumbnails on, save compression off.
- [8.3.1 launcher template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/emulatorLauncher.cfg):
  `saves=.\..\saves` relative to the selected launcher installation.
- [Core-info observations](https://github.com/libretro/libretro-core-info/tree/eac3a2784d428444aa2bd472039b5c5540141af1):
  each issue links its exact `.info` file. `display_version` is upstream metadata,
  **not the version/hash of an installed RetroBat Windows DLL**.
- RetroArch **v1.22.2 source reference**, not a claimed RetroBat binary pin:
  [configuration/include/append/override precedence](https://github.com/libretro/RetroArch/blob/v1.22.2/configuration.c),
  [library-name/content sorting and subsystem save naming](https://github.com/libretro/RetroArch/blob/v1.22.2/runloop.c),
  [state slots](https://github.com/libretro/RetroArch/blob/v1.22.2/command.c),
  [state compression and thumbnails](https://github.com/libretro/RetroArch/blob/v1.22.2/tasks/task_save.c).
- [Pinned libretro documentation](https://github.com/libretro/docs/tree/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library):
  per-core source links appear in the status documents.

The following launcher source was read as **comparison evidence only**:
[LibRetro.Generator.cs](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/LibRetro.Generator.cs)
and [EsSaveStatesExtensions.cs](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/EsSaveStatesExtensions.cs).
That revision generates `<configured saves>/<system>` for saves,
`<configured saves>/<system>/LR-amiberry` for Amiberry, and enables save
library-name sorting only for Dolphin. States come from the effective
`es_savestates` emulator directory/default-core directory, substituting
`{{system}}`, `{{emulator}}`, `{{core}}`; absent entries fall back to the
system save root. `retroarch.*` user settings can override generated values.
The launcher revision bundled in **8.3.1 was not established**. Therefore these
paths are not hard-coded as release defaults; the supplied generated launch
configuration remains mandatory. A missing state directory stays unknown,
not guessed from the template or installation profile.

## Shared implementation

`retroarch_saves.CORE_EVIDENCE` is data, not a parallel installation/runtime
registry. `core_capability` uses F2's existing `Capability` states and reports
only automated naming evidence. Arduous and BK additionally cite implemented
serialization source, preserving their conflicting raw core-info values
separately; a malformed/nonempty flag is never coerced to support.
`resolve_core_artifacts` consumes the existing
`InstallationProfile`, `LaunchContext` and F3 `SaveIdentity`, verifies exact
launched member and installation, and uses the F3-02 directory resolver.
It requires the actual library name (not the DLL key or guessed `.info`
corename), explicit launch working directory/home, generated config and all
appendconfigs/session directory overrides. Base -> append -> core ->
content-directory -> game -> session layering is read-only.

For a single, explicitly exclusive content member, frontend state names are
`<launched stem>.state` (quick/slot zero), `.state<N>` and `.state.auto`,
with the corresponding state filename plus `.png` for a thumbnail when
present. The helper returns a companion path; it does not claim a native
thumbnail exists. The old RomM state-slot aliases/fallback behavior is retained
for existing Linux/Decky callers; the new installation seam rejects unknown
slots and canonicalizes numeric aliases to the frontend integer spelling.
Per-content naming does not authorize an archive-member, link/subsystem,
multi-disc or same-stem collision mapping: unresolved member sets and shared
ownership are explicitly refused.
Known DoubleCherryGB linked-player variants and bsnes/bsnes-hd SGB/Sufami
variants refuse all artifacts, even if the caller asserts exclusive ownership.
The selected ROM inventory is scanned read-only for case-insensitive
same-stem collisions in the effective destination. Collisions are refused
until effective content-directory overrides/sorting separate the roots.
Enumeration errors propagate; linked ROM directories and linked content or
destination ancestors cannot provide exclusive ownership evidence. The checks
reuse the shared save adapter's symlink/Windows reparse-point predicate rather
than overlooking junction aliases with a POSIX-only symlink check. This is
deliberately conservative, including same-stem auxiliary content files: a
multi-file set requires a format-aware binding rather than a blanket assertion.

Only specifically documented save extensions are admitted in the table.
Missing/false `libretro_saves` is **not** proof that a computer cannot write
to disks, EEPROM, or other storage. Missing formats remain unknown and raise
an explicit unsupported operation, rather than silently importing `.srm`.
Shared memory cards/HDD/NAND/firmware/containers have no generic file fallback.
The existing format-aware GameCube/3DS helpers are not wired to a new core
without region/title/account/version evidence. All whole-root operations are
refused even when an `.info` file says saves are supported.

Paths feed existing `FileSaveAdapter` and `replace_artifacts`; no new payload
format, shell branch, automatic installation capability promotion, backend
production routing, or service/tray/lifetime behavior is introduced.
Installation routing to this opt-in seam and capture of generated runtime
configs remain open. Core-specific source metadata cannot lift that gate.

## Fixture evidence and recovery

`engine/tests/test_retroarch_roundtrips.py::CoreEvidenceTests` iterates every
listed variant (including explicit Dolphin/triforce refusal), exercising
quick/zero/42/auto names and paired synthetic state/PNG byte round trips or
explicit source/ownership refusal for all those slots. Every variant also exercises documented save
formats or explicit unknown refusal, plus shared-storage/subsystem refusal.
Additional fixtures cover manifest reconciliation, installation/member
identity, missing effective roots, append/core/content/game/session precedence,
actual library-name sorting, and launch-relative paths. Existing tests cover
paired failure rollback, unique backups, raw/gzip/RZIP byte preservation,
running-writer rejection and migration rollback.

These are synthetic files, not playable save formats or observed NTFS writes.
The new filename seam does not transform codecs, migrate settings or authorize
cross-OS transfers. File envelopes preserve the existing exact
runtime/core/version/member/slot/format compatibility checks and deny
unevidenced OS pairs. Close the owning emulator before restore. Existing
`.backup-*`/`.local-*` files retain originals; paired failed writes attempt
rollback and report retained recovery paths if rollback fails. Recover a
verified original with the emulator stopped and keep the backup until a
successful native load. Power-loss durability and live migration/rollback
remain open.

Full command outcomes and commits are recorded in the batch result log:
`_logs/core-b1.result.md` outside the worktree. No desktop/UI files changed.
The suite's existing pure fixture manager is explicitly idle instead of
probing real emulators/network endpoints on this shared host; dedicated
process/guard tests remain in place.

### First-pass recorded verification (2026-11-28; superseded below)

| Command | Result |
| --- | --- |
| `python3.13 -m venv .venv && .venv/bin/pip install -e engine && .venv/bin/pip install -e 'app[test]'` | Passed; CPython 3.13.16. |
| `.venv/bin/python engine/tests/test_retroarch_roundtrips.py` | Passed: 34 tests; 25 cores, 48 brief variants, 43 admitted state-naming variants, four documented battery-naming variants. |
| `cd app && ../.venv/bin/pytest -q` | Failed: 29 failed, 622 passed, three skipped (152.62 seconds). |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | Configuration failure: nine pre-existing test files are unclassified; no engine scripts executed by this command. |
| `git diff --check` | Passed. |
| Desktop `npm ci`, typecheck, build, tests | Not run: neither `desktop/` nor `ui/` changed. |

The integration source baseline is **`7c098769c2dc011be76e6011bee74c65ae197a2c`**.
A read-only `git archive` source snapshot inside this worktree's ignored
`.venv` reproduced the exact same 29 backend failure names, 622 passes and
three skips (154.01 seconds), and the same engine classification error.
Failures include inherited updater/HostProfile contract conflicts, installation
error handling, desktop startup error wrapping and a path-fixture conflict;
those unrelated implementations were not changed.

Because the required engine command cannot pass its existing inventory gate,
an additional **diagnostic, not gate-passing** run invoked all 101 scripts
through existing `test_support.run_child` with isolated fixture roots.
It recorded 87 passed and 14 failed. All 14 failure categories reproduced on
the baseline source snapshot: native Sigil/process fixtures, frontend sync
safety, save-adapter ownership, server deletion, Windows lifecycle fixtures,
two unexpected skips and one zero-test script. The baseline's old RetroArch
round-trip script also failed (28 cases, six failures and two errors);
the current 34 cases pass after explicitly supplying the pure fixture
manager's idle process state. No production process guard was weakened.

Thus the provided six-failure historical summary does **not** describe this
integrated baseline. No runner inventory was rewritten, skip hidden, failing
test excluded, or unrelated integration failure repaired to manufacture a
green full suite.

## Live acceptance still open for every issue

Record Windows 11 x64 build, RetroBat/launcher/RetroArch versions, core DLL
hash/version, RomM version/platform/ROM-file identity, actual launched member,
region and complete effective configs/options. Run supported battery and
every state/thumbnail class in-core, transfer both ways to a compatible Linux
runtime, load progress, reject incompatible versions/options, seed unrelated
shared-storage data, and demonstrate backup, failed-write recovery and
migration/rollback. Native missing features need binary/version-specific
authoritative proof; source metadata alone does not close an issue as N/A.

## Second-pass depth and review

The per-core status documents now cite immutable source for these findings:

- Arduous implements CPU/display/EEPROM serialization despite false state
  metadata/docs, and exposes 1024-byte EEPROM as SAVE_RAM. Frontend state and
  `.srm` naming are admitted with synthetic envelope/backup fixtures, not native
  fidelity claims; source timer/interrupt serialization TODOs remain relevant.
- BK implements state serialization despite malformed metadata/stale docs.
  Its SAVE_RAM is concatenated floppy storage, so only frontend state naming
  is admitted; generic disk save restoration remains explicitly refused.
- bsnes-hd's own source settles exclusive SNES `.srm` naming independently of
  bsnes. RTC handling is Game Boy-specific in this fork, so SNES `.rtc` is not
  inherited. SGB remains refused for unresolved member ownership.
- Ardens uses `ardens_<game_hash>.save` in its frontend save root. A guessed
  content `.srm` cannot replace this native EEPROM/FX container; hash binding
  and container ownership remain open and its seeded refusal fixture preserves
  unrelated native data.
- DeSmuME 2015's Windows Makefile/path initialization was traced explicitly.
  No captured installed Windows Battery root was established, so it remains
  refused rather than silently inheriting the newer core's root.

The shared data table covers 25 cores and all 48 brief variants: 40 admitted
state-naming variants, eight explicit state refusals, and seven variants with
source-documented battery naming. Every live Windows/Linux acceptance item
remains open. No shell, UI, installation-routing or lifetime policy was added
by this pass. Integration's shell changes are inherited, not batch edits.

### Fresh verification

Verification uses the existing worktree CPython 3.13.16 environment. No
dependency manifests changed or packages were missing, so no reinstall was
necessary. Final implementation commit: `0a81a0cd5811cf3079599913232183dc24375e40`.

| Command | Second-pass result |
| --- | --- |
| `.venv/bin/python engine/tests/test_retroarch_roundtrips.py` | Passed: 44 tests, zero failures/errors/skips; 0.694 seconds. |
| `cd app && ../.venv/bin/pytest -q` | Passed: 717 tests, zero failures/skips; 135.40 seconds. |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | Exit 1: 99 selected files, 93 passed, six inherited macOS failure groups; two documented native-library exclusions. Core fixtures passed all 44 tests. |
| `cd .venv/core-b1-second-baseline/engine && ../../bin/python tests/run.py --native test_bios_readiness_sigil test_dreamcast_sync test_emulator_saves_process test_play_sessions_linux_boot test_switch_content_sigil test_title_ids_sigil` | Exit 1: exactly the same six failing files. Snapshot derived read-only from integration `1dddcd4`, inside this worktree, then removed. |
| `git diff --check` and batch/manifest/receipt reconciliation | Passed: 25 cores, 48 variants, all five acceptance rows per issue. |
| Desktop/UI/npm and live Windows/Linux emulator tests | Not run: shell changes were inherited from verified integration, not edited by this batch; native device acceptance remains open. |

No own failure remains. The inherited groups are `test_bios_readiness_sigil.py`,
`test_dreamcast_sync.py`, `test_emulator_saves_process.py`,
`test_play_sessions_linux_boot.py`, `test_switch_content_sigil.py` and
`test_title_ids_sigil.py`. None is owned by this batch, so their platform/native
boundaries were not rewritten. Research downloads and the baseline snapshot
were removed; bounded verification logs remain ignored in `.venv`.
