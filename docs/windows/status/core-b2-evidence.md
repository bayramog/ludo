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

Close the owner before restore. Preserve the original and recovery copies;
restore a selected `.backup-*` or `.local-*` file only after confirming its
member/runtime/format. Reported `.ludo-restore-*` recovery directories must
not be discarded after failed rollback. No schema/content migration is
introduced, so rollback is reverting the implementation with saves left
untouched. Power-loss recovery and launch exclusion against an external
emulator remain live requirements.

Batch verification and commit IDs are recorded in the external
`_logs/core-b2.result.md`; no fixture result closes a live acceptance item.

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
