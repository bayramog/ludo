# CORE batch #45-#69: source and fixture evidence

Research date: 2026-11-28. **Automated file contracts only, not Windows support.**
No Windows device, core binary, ROM, RomM server or cross-OS emulator transfer
was available. Source revisions below are research pins, **not** versions of
the core DLLs shipped with RetroBat 8.3.1.

## Existing contracts and boundaries

`retroarch_saves.core_file_adapter` is an opt-in extension of the existing
RetroArch resolver, `InstallationProfile`, `LaunchContext`, `SaveIdentity`
and `FileSaveAdapter`; it does not replace the legacy sync wire protocol or
enable an installation capability globally. It requires the selected profile,
an actual resolved content file within its ROM root, matching exact relative
member identity, runtime/core versions and the generated configuration.
No guessed archive member, title-to-RomM mapping or core-name title-casing is
accepted. There is no new shell, service, tray or lifetime behavior.
Legacy Linux desktop and Decky call paths are unchanged.

The data table grants only researched exclusive file formats. Custom arcade
files, VMUs, ADAM media, shared BRAM/cards, Java RMS and unknown containers
have no generic whole-file fallback. This does not disable or validate legacy
format-aware adapters; those still need installation- and core-specific
evidence. Only a caller with exact launch/runtime facts can use the new seam.

File envelopes retain exact bytes and existing identity/version/slot checks,
stage and back up before replacement, and refuse unproven Windows/Linux pairs.
The empty cross-OS policy is deliberate. State files remain opaque:
raw/gzip/RZIP are not transcoded. A same-version synthetic restore does not
prove that an emulator can deserialize it or that differing core options,
firmware, region, disc sets or hardware-renderer state are compatible.
State PNG paths are `<state filename>.png`; paired writes reuse
`replace_artifacts`, not a new codec. Identity-bearing thumbnail-envelope
integration remains open; synthetic paired writes are not live round trips.

## Roots and overrides

The [pinned RetroBat 8.3.1 template][template] sets
`savefile_directory = ":\saves"`, an empty `savestate_directory`,
`rgui_config_directory = ":\config"`, save sorting by core on,
state sorting off, thumbnails on and auto-save/load off. These are **template
values, not effective launcher values**.

[RetroBat's state-manager documentation][states] describes
`<configured saves>/<system>/libretro.<core>` for states.
The [launcher source][launcher] generates a system save root and state-manager
root, and chooses core sorting using `CoreSaveSort`; it can overwrite template
settings. Its reviewed revision is later than the release and has not been
established as the 8.3.1 launcher revision. Therefore exact 8.3.1 generated
defaults/core-sort membership remain **open**, not silently copied from master.
User relocation of `saves`, launcher settings, generated config, core/game
overrides, appendconfig and launch CWD must be captured on the target install.

The existing resolver reads base/includes, core, content-directory, game and
explicit session settings; core names in the table are source library names,
not ROM system names. It handles application `:/`/`:\`, content/core sorting
and in-content settings. Profile roots are explicit fallback roots, not proof
of RetroBat defaults. Supply the actual generated config and resolved session
settings; parsing external launcher appendconfig/command-line context is still
open. Synthetic roots test configuration behavior, not an executed launcher.
Relative paths retain the existing caller-CWD semantics; production Windows
launch-CWD capture and native drive/UNC access remain open.

The base config and application directory must belong to the selected root.
Known explicit external override destinations are still resolved, not
redirected into another installation. The caller must explicitly attest
exclusive file ownership using the existing adapter's `exclusive` contract;
matching a content stem alone does not prove that two ROMs with identical
names do not collide. The default refuses construction. Production RomM
mapping, collision detection and launch-context wiring remain open.
Per-game Sega CD BRAM additionally refuses case-insensitive regional filenames
(`scd_U/E/J.brm`) and size-specific cart filenames, including another game's
cart suffix. An exclusive-ownership assertion cannot authorize those reserved
destinations. The reviewed Genesis/Wide source's BRAM option and cart-size
handling establish those names; fixtures retain unrelated bytes on refusal.

## Authoritative research pins

| Source | Reviewed revision / relevant evidence |
| --- | --- |
| [RetroBat manifest][manifest] | 8.3.1; every system variant comes from the supplied issue brief and pinned manifest, not RomM metadata |
| [RetroBat configuration][template] | 8.3.1; template directory/auto-state/sorting values |
| [RetroBat launcher][launcher] | `2b713647a29747d7838c66d77abbad95f928028b`; generated roots and subsystem selection, not release proof |
| [libretro documentation][docs] | `f25e7dda983271162e4bbb8ca247129d361f8f77`; per-core feature/directory/option sections |
| [libretro core information][info] | `eac3a2784d428444aa2bd472039b5c5540141af1`; library names and serialization capabilities; missing entries are not proof of absence |
| [RetroArch][ra] | v1.22.2; frontend file/slot naming, config layers, sorting and state byte handling already researched by F3-02 |
| [Gambatte source][gambatte] | `b14881d382d251c75dcf465ccc9e0f1e1bb39ca9`; `RETRO_MEMORY_SAVE_RAM` and `RETRO_MEMORY_RTC` expose separate `.srm`/`.rtc` components |
| [FreeChaF source][freechaf] | `76c7a84f1f7e80f3e6f2bba96fe100cb24e99124`; serialization exists; SAVE_RAM/RTC cases commented out, not frontend battery storage |
| [FB Alpha 2012 source][fba2012] | `0ce31536bef3162fe7e69ff5f555334ec4913cef`; driver-name `.fs`, null frontend save memory |
| [FBNeo source][fbneo] | `85c89235d5358aa3282d78d837e7682f77dee82f`; `fbneo/` EEPROM directory, per-driver `.fs`, per-game or `shared.memcard` |
| [Genesis Plus GX source][genesis] | `51348f65738b0c75f4b8b4488fbc67645e3769af`; per-BIOS/per-game BRAM and size-specific RAM-cart filenames; differs from simplified documentation |
| [Genesis Plus GX Wide source][wide] | `b7ad005431f5f0b55e559f6d598d1ed2479bf13b`; same reviewed BRAM layout but fork-specific option prefix and library name |

All per-core documentation links in individual status files point to the
reviewed docs pin. A native-feature absence applies only to the researched
source; DLL/version-specific N/A acceptance remains open.

## Fixtures and recovery

`engine/tests/fixtures/retroarch/core-b2.json` independently enumerates all
brief variants and expected safe components/state capabilities.
`CoreFileTests` in `test_retroarch_roundtrips.py` exercises every variant:
exclusive file pack/restore and backup where whitelisted, quick/1/42/auto
state names and PNG writes where researched, explicit unknown/unsupported
results otherwise, and refusal of card/HDD/NAND/container formats. Game
overrides, combined sorting, no discovery writes, member/version/OS refusal
and invalid slots have additional focused checks. Existing F3-02 fixtures
cover failed paired writes, backup preservation, rollback, running owners,
compressed bytes and slot-copy collisions.
Additional batch fixtures cover generated system/state-manager-shaped roots
and explicit session relocation for every researched variant, plus RTC
running-owner and failed-write backup preservation. Generated-shaped fixtures
are not claims that the reviewed later launcher matches the 8.3.1 binary.
Game override fixtures now exercise every supported variant, including each
supported member of a partial state policy, rather than just each core's first
variant. Unknown/unsupported variants are also refused under those overrides.

Close the owner before restore. Preserve the original and recovery copies;
restore a selected `.backup-*` or `.local-*` file only after confirming its
member/runtime/format. Reported `.ludo-restore-*` recovery directories must
not be discarded after failed rollback. No schema/content migration is
introduced, so rollback is reverting the implementation with saves left
untouched. Power-loss recovery and launch exclusion against an external
emulator remain live requirements.

Batch verification and commit IDs are recorded in the external
`_logs/core-b2.result.md`; no fixture result closes a live acceptance item.

## Second-pass source depth

All revisions below were read from public upstream sources on 2026-11-28;
none is asserted to be the DLL/JAR shipped with RetroBat 8.3.1.

| Core | Pin and source-established facts |
| --- | --- |
| Alpha | [libretro/fbalpha `b25b724ba2046f00f6615a6ffd4eed85a7e367a0`](https://github.com/libretro/fbalpha/blob/b25b724ba2046f00f6615a6ffd4eed85a7e367a0/src/burner/libretro/libretro.cpp): `FB Alpha`, frontend serialization, native `fba/<driver>.fs`. Six ordinary state variants settled; driver saves still refused. |
| Geolith | [libretro entry point `f91bfdee1e821c4078cea68187f72d7ee0f59d1b`](https://github.com/libretro/geolith-libretro/blob/f91bfdee1e821c4078cea68187f72d7ee0f59d1b/libretro/libretro.c) and [native storage](https://github.com/libretro/geolith-libretro/blob/f91bfdee1e821c4078cea68187f72d7ee0f59d1b/src/geo.c): per-content `.nv`/`.srm`/`.mcr`/`.brm`; native NVRAM/cartridge RAM are exclusive file contracts, card containers are not. Filename/destination buffer bounds are enforced by refusal. Cartridge `.neo` only; no CD contract borrowed for `neogeo`. |
| FreeJ2ME | [core `eb4ac87e9a0b212ba701691eb67ee4892b2b1173`](https://github.com/hex007/freej2me/blob/eb4ac87e9a0b212ba701691eb67ee4892b2b1173/src/libretro/freej2me_libretro.c), [MIDlet loader](https://github.com/hex007/freej2me/blob/eb4ac87e9a0b212ba701691eb67ee4892b2b1173/src/org/recompile/mobile/MIDletLoader.java), [RecordStore](https://github.com/hex007/freej2me/blob/eb4ac87e9a0b212ba701691eb67ee4892b2b1173/src/javax/microedition/rms/RecordStore.java): `freej2me/rms/<MIDlet-1 display name without colons>/<record store>`, with collision risk; explicit unsupported result, not a JAR-stem guess. |
| Frodo | [core `891d20102a8894dd4fce73fb8bd2f623483fd05f`](https://github.com/libretro/frodo-libretro/blob/891d20102a8894dd4fce73fb8bd2f623483fd05f/libretro/core/libretro.cpp), [D64 drive](https://github.com/libretro/frodo-libretro/blob/891d20102a8894dd4fce73fb8bd2f623483fd05f/Src/1541d64.cpp): mounted image opened `r+b`, write-protected `rb` fallback, in-place sector writes. Shared/multi-title media copying remains refused. |
| Expanded candidate | [BillyTimeGames `dea3528cc0e3f54098e1fb91e3ae7e0e5d90a590`](https://github.com/BillyTimeGames/Genesis-Plus-GX-Expanded-Rom-Size/blob/dea3528cc0e3f54098e1fb91e3ae7e0e5d90a590/libretro/libretro.c) has SRAM/states and parent library/option names, but no authoritative 8.3.1 alias/build linkage was found. Expanded remains unknown, not silently identified with this candidate. |

The fixture independently records expected library directories instead of
deriving path expectations from the implementation table. Per-game BRAM options
are fixture data and exercised by the all-variant save round-trip loop, in
addition to the negative/shared-storage cases. Production policy remains one
data-driven table, not duplicated per-emulator adapters. Non-RetroArch runtime
profiles are refused even if the caller supplies a matching foreign identity.
The [Gearsystem source pin `bcf7408f1b6872016d1492536ec9c9cab7ce7b10`](https://github.com/drhelius/Gearsystem/blob/bcf7408f1b6872016d1492536ec9c9cab7ce7b10/platforms/libretro/libretro.cpp)
also confirms that the `gg_link_2p` subsystem overrides the link-enable option.
The single-member adapter now requires both captured `gearsystem_link_enable =
"Disabled"` and an explicitly empty subsystem. Missing facts return unknown;
linked sessions return unsupported. This is shared engine policy, not a shell
branch or a claim that production launch capture has been wired.
Save-root game overrides now exercise every safe component/variant too.

## First-pass verification (historical)

CPython 3.13.16, macOS arm64 (Darwin 27.2.0), 2026-11-28.

| Command / check | Result |
| --- | --- |
| `python3.13 -m venv .venv && .venv/bin/pip install -e engine && .venv/bin/pip install -e 'app[test]'` | Passed; pip output was quiet |
| `.venv/bin/python engine/tests/test_retroarch_roundtrips.py CoreFileTests` | Passed: 6 test methods, all 25 issues / 72 variants, including intentional unsupported/unknown cases |
| Brief/fixture/status audit | Passed: exact ordered manifest lists and five acceptance rows for each issue |
| `cd app && ../.venv/bin/pytest -q` | Failed: 29 failed, 622 passed, 3 skipped; application/update/profile/release integration failures in unchanged code |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | Blocked before execution: nine existing files are unclassified in `scripts/test-platforms.json` |
| Supplemental all-script execution using existing `scripts/test_support.run_child` and its isolated fixture environment | 86 passed, 15 failed, 101 scripts; no exclusions or hidden skips; not a replacement claim that `tests/run.sh` passed |
| Final full `test_retroarch_roundtrips.py` | 34 methods executed; 6 failure assertions and 2 errors in unchanged original cases; all 6 added methods passed |
| Original pre-batch RetroArch test source executed in memory against unchanged resolver/sync functions | Same 6 failure assertions and 2 errors across 28 original methods; reproduced without modifying any worktree |
| `git diff --check` | Passed |

The reported integration result file was absent at task start. The current
integrated suite differs from the supplied historical six-failure baseline:
it has 101 engine scripts, split native/process tests and an incomplete runner
inventory. No unrelated runner, updater, application or lifecycle code was
repaired or bypassed in committed code. No desktop/UI files changed, so npm
checks were not required. This batch remains partial because of these existing
verification blockers and all outstanding Windows/core/version evidence.

[manifest]: https://github.com/RetroBat-Official/retrobat/blob/8.3.1/system/templates/emulationstation/es_systems.cfg
[template]: https://github.com/RetroBat-Official/retrobat/blob/8.3.1/system/templates/retroarch/retroarch.cfg
[states]: https://wiki.retrobat.org/advanced-features/save-states
[launcher]: https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/LibRetro.Generator.cs
[docs]: https://github.com/libretro/docs/tree/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library
[info]: https://github.com/libretro/libretro-core-info/tree/eac3a2784d428444aa2bd472039b5c5540141af1
[ra]: https://github.com/libretro/RetroArch/tree/v1.22.2
[gambatte]: https://github.com/libretro/gambatte-libretro/blob/b14881d382d251c75dcf465ccc9e0f1e1bb39ca9/libgambatte/libretro/libretro.cpp
[freechaf]: https://github.com/libretro/FreeChaF/blob/76c7a84f1f7e80f3e6f2bba96fe100cb24e99124/src/libretro.c
[fba2012]: https://github.com/libretro/fbalpha2012/blob/0ce31536bef3162fe7e69ff5f555334ec4913cef/svn-current/trunk/src/burner/libretro/libretro.cpp
[fbneo]: https://github.com/libretro/FBNeo/blob/85c89235d5358aa3282d78d837e7682f77dee82f/src/burner/libretro/libretro.cpp
[genesis]: https://github.com/libretro/Genesis-Plus-GX/blob/51348f65738b0c75f4b8b4488fbc67645e3769af/libretro/libretro.c
[wide]: https://github.com/libretro/Genesis-Plus-GX-Wide/blob/b7ad005431f5f0b55e559f6d598d1ed2479bf13b/libretro/libretro.c

## Second-pass verification

The integration snapshot actually merged was `1dddcd499ccdaca13fd20c63c0a273b09cdebaff`
in merge `250c24a`. Its one conflict retained both the batch factory/policies and
the integration's shared `save_adapters.replace_artifacts` transaction owner;
the superseded local writer and unused imports were not restored.
The integration branch subsequently advanced externally. Baseline comparisons
are pinned to the merged parent, not attributed to this batch from a diff
against that moving branch.

Fresh final verification at code commit `6bb7c1d`, CPython 3.13.16/macOS arm64:

| Command/check | Result |
| --- | --- |
| `cd app && ../.venv/bin/pytest -q` | Passed: 717 tests, zero failures/skips, 135.03 seconds |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | Exit 1: 99 selected files, 93 passed, six inherited macOS failure groups, two documented native-library exclusions |
| `.venv/bin/python engine/tests/test_retroarch_roundtrips.py CoreFileTests` | Passed: ten methods, all 25 issues / 72 variants, including reserved BRAM, native filename bounds, linked-session and container refusal cases |
| Full RetroArch script through the canonical engine runner | Passed: 38 methods, zero failures/errors/skips |
| Ordered brief/fixture/status audit | Passed: every exact manifest list matches; 25 receipts with five acceptance rows each |
| `git diff --check` | Passed |

The six failed files are `test_bios_readiness_sigil.py`,
`test_dreamcast_sync.py`, `test_emulator_saves_process.py`,
`test_play_sessions_linux_boot.py`, `test_switch_content_sigil.py`, and
`test_title_ids_sigil.py`. They are unchanged from the merged integration parent
and match its documented final six groups. Neither the failed scripts nor
their native/process boundaries belong to this batch. **Own failures: zero.**
No inherited failure remains in a batch-owned file. The two exclusions are
`test_save_convert.py` and `test_sigil_saves.py`, not executed passes.

Compared with the first-pass historical results, integration resolved the
application failures, runner inventory blockage, original RetroArch failures
and other non-baseline engine failures. They were not bypassed or counted as
passing without execution. Final logs are ignored local artifacts in
`.venv/verification-second/app-final.log` and `engine-final.log`.
No desktop/UI code was changed by this second pass, and no desktop validation
or native Windows/live emulator execution is claimed.
