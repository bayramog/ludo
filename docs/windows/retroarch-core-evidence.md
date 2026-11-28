# RetroArch core evidence: #20 through #44

**Automated contracts only; no Windows support acceptance.** Researched
2026-11-28 on macOS with Python 3.13.16. No emulator binary, commercial
ROM, Windows device, RomM instance or compatible Linux transfer was used.
The supplied `integration.result.md` did not exist; the checked-in F0-F5
status documents and adapter implementations were inspected instead.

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
only automated naming evidence. `resolve_core_artifacts` consumes the existing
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
slots. Per-content naming does not authorize an archive-member, link/subsystem,
multi-disc or same-stem collision mapping: unresolved member sets and shared
ownership are explicitly refused.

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
explicit native-metadata refusal. Every variant also exercises documented save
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

## Live acceptance still open for every issue

Record Windows 11 x64 build, RetroBat/launcher/RetroArch versions, core DLL
hash/version, RomM version/platform/ROM-file identity, actual launched member,
region and complete effective configs/options. Run supported battery and
every state/thumbnail class in-core, transfer both ways to a compatible Linux
runtime, load progress, reject incompatible versions/options, seed unrelated
shared-storage data, and demonstrate backup, failed-write recovery and
migration/rollback. Native missing features need binary/version-specific
authoritative proof; source metadata alone does not close an issue as N/A.
