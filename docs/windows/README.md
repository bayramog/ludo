# Windows port baseline · 26 December 2026

The first x64 release targets the emulator functions available on Linux. A RetroArch smoke test can qualify an internal build only. RetroBat follows the standalone package. EmuDeck and ES-DE follow RetroBat. W1 changes tests and review data only.

## Reproduce the comparison

| Reference | Commit |
| --- | --- |
| [rommapp/ludo dev](https://github.com/rommapp/ludo/commit/d1dcda4d1f961765468f1d05ffcecdffac5a60b2) | `d1dcda4d1f961765468f1d05ffcecdffac5a60b2` |
| [bayramog/ludo draft 254](https://github.com/bayramog/ludo/pull/254) | `0e8b3b21cc3d0dc29fc59c55699c37b1bb9274dc` |
| Draft base in the personal fork | `2d6d04444f4dd8e5e9bed88ea29eee8134b75a02` |
| Merge base of dev and the draft | `879a0b53270e8c42b1e380770fc02057fd4ae5bf` |
| Local fix/win-shared-save-adapters | `9c26e84edcd863b187cde56a12bb54239ef88d37` |
| Merge base of the draft and the adapter branch | `56f3138b9e3b0c1010c3e3b5ca33cb777c6c03df` |

[Source map](source-map.tsv) has one row per distinct path across the draft, divergence and adapter comparisons. Reproduce each with `git diff --name-status --find-renames BASE TIP`. A and M mean added and modified. A dash means the path did not change in that comparison.

* **pr254** compares the draft base with the draft tip. 597 paths across 468 commits.
* **fork** and **upstream** compare the common ancestor with the draft and dev respectively. The fork has 589 changed paths across 470 commits. Upstream has 259 changed paths across 167 commits. Only the upstream entries relevant to the source map appear here. The 59 paths changed on both sides require review. Counting paths cannot predict merge conflicts.
* The draft base differs from the common ancestor. 11 paths are unique to the draft comparison and three to the divergence comparison. Those three cover settings persistence and the webbrowser import guard. Preserve the tests even where the draft view omits them.
* **adapters** compares the adapter merge base with the side branch. Its two commits touch 17 paths, one shared with the other lists. Review the 16 extra paths separately. The combined inventory has 616 paths.
* **same_as_dev** compares the two tips directly. Six paths have identical final content and mode. A dash denotes side-branch-only data.

### What stays in dev

Keep [#93](https://github.com/rommapp/ludo/pull/93) at `95cae47f`, [#114](https://github.com/rommapp/ludo/pull/114) at `cb099b5e` and [#121](https://github.com/rommapp/ludo/pull/121) at `622d7173`. Preserve worker ownership, Windows backend cleanup and nested Switch base resolution. The current device and save protocol stays authoritative. Never replay the integration merge, copy the old release repository default or ship its DLL.

`app/ludo_app/host.py` supplies a frozen HostProfile to one LudoBackend. The desktop HTTP and Decky RPC transports share that backend. Keep `ui/host/contract.ts` and both host adapters in step. Expose capabilities through adapters. Keep platform checks out of shared screens. Keep installation roots separate from user profiles. A missing optional frontend cannot disable the standalone path.

## Review units in suggested PR order

Each source-map group points to one unit below. Use the scoped test names in [the parity table](parity.tsv) for each emulator. Existing tests use their file stem without the test_ prefix. A new test scenario in the last column remains a requirement until it has run.

| Group | Order / phase | Decision and boundary | Regression or acceptance check |
| --- | --- | --- | --- |
| EQ | 00 · W1 | Skip identical endpoint files, including backend-env.cjs and its tests. | Compare file modes and blobs. Run backend-env.test.mjs. |
| UP | 00 · W1 | Keep current upstream versions of PR-base-only changes, including the Linux Sigil build and generated platform table. | Check the merge base and the two Linux architecture jobs. |
| BASE | 00 · W1 | Keep dev locking, atomic settings and backend lifetime. Retain the older settings cases as test inputs. Do not reintroduce unlink-on-release or a second lifecycle workflow. | process_lock, settings_file, autosync_restart, device_installs and the native backend matrix. |
| HIST | 00 · W1 | Use the old generated plans and evidence as historical fixtures. Exclude tracking, previous run results and old CI baselines from the release. | Check that stale evidence cannot mark any parity row complete. |
| SPLIT | 01–15 | Split backend.py and sync_core.py by the function table below. Both have evolved on both sides. | Require a focused test from each affected unit, plus host_profile and both CI host jobs. |
| BIN | 01 · W2 | Rebuild the x64 PE and notices from the current pin. Reuse architecture and dependency verification ideas. Resolve wheels against current pyprojects. | Verify architecture, imports, package data and license inventory. Load the DLL in a clean x64 process. |
| ABI | 02 · W2 | Adapt absolute library discovery and archives.extract. Retain current Sigil V2 functions. Check bundled 7-Zip by OS as well as CPU. | sigil_saves, bundled_7zz, save_convert. Test write_at, a missing dependency, cancellation and a rejected conversion with the old save intact. |
| HOST | 03 · W3 | Adapt desktop_host and update capabilities. Keep upstream release identity. Manual updates for the first Windows package. | host_profile, host-shell.test.mjs and appimage_arch. Confirm no Windows AppImage or fork update request. |
| PATH | 04 · W3 | Port canonical_fs_path and profile isolation selectively. Resolve installed and portable locations and Windows device identity before registration. | profiles, settings_file, token_bound_device. Add drive, UNC, long path, Unicode, case alias and atomic replacement cases. |
| RPC | 05 · W3 | Adapt wait_rpc_result and bounded status probes without blocking the shared library or duplicating polling. | rpc_io, cancel_download. Simulate a slow emulator, disconnection and recovery with one in-flight request. |
| UI | 06 · W3 | Keep the shared core and build picker. Split installation/setup and RetroBat parts out of the draft components. | emulator-banner.render.test.mjs, routes.render.test.mjs, switch-emulator.render.test.mjs. Run the built desktop and Decky typecheck. |
| PAD | 07 · W3 | Port controller cleanup and focus fixes independently of RetroBat controller forwarding. | native-input-keymap.test.mjs and focus-walk.render.test.mjs. Test reconnect and a held key at 150% DPI. |
| SW | 08 · W3.1 | Adapt Windows paths and native dependencies. Keep dev Switch selection, title resolution, content and mod transactions. | switch_content, switch_mods_import, switch_nsz and each Switch row. Changing emulator must keep profiles distinct. |
| CARD | 09 · W3.2–3 | Compare Cemu MLC paths and per-game PCSX2 links with current account and card logic. Use the current title units. | cemu_sync, ps2_channels, pcee2_card. Restore one game and compare the second title before and after. |
| PROC | 10 · W4 | Adapt runtime_pids and play_sessions lifecycle using native process information. Preserve Linux ProcWatch. Treat inaccessible process state as uncertain. | proc_watch, play_sessions, no_pull_during_play. Exercise PID reuse, suspend, owner loss, blocked reads and graceful exit. |
| SAVE | 11 · W5.1 | Reuse discovery and idle-write guards from retroarch_saves, standalone_saves and save_adapters. Retain dev file and directory implementations. | folder_saves, restore_folder, gamecube_sync. Test duplicate paths, alternate roots and interrupted restore. |
| SYNC | 12 · W5 | Compare filename normalization, ambiguous ROMs and state suffixes. Keep save_channels and unit_channels as the single protocol implementation. | save_channels, snapshot_states, foreign_saves, latest_state_shared_folder. Replay a queued write exactly once. |
| AD | 13 · W5 | Extract useful synthetic cases from the side branch. Keep the current title-aware Sigil writer as the only writer to a shared disk. | xbox_saves, xbox360_saves, ps2_memcard, unit_channels. Round trip two titles on copies and verify isolation. |
| TRAY | 14 · W4 | Separate the draft tray, login preference and session-end handler from backend ownership. Closing the UI must preserve an active emulator. | backend-lifecycle.test.mjs, windows_process_tree.py. Check exit, user sign-out and a failed flush separately. |
| PK | 15 · W6 | Rework verified_python, stage_sources, after-pack and installer paths around one x64 runtime. Keep Linux and Decky outputs. | Both artifacts must start without system Python. Check upgrade, uninstall and portable root relocation with user saves preserved. |
| CI | 16 · W7 | Add native jobs to the current workflows selectively. Keep the engine script harness and real render skip guards. | Require nonzero test counts, Linux, both Sigil architectures, Decky, Windows lifecycle and locks. |
| AC | 17 · W8 | Reuse the clean-user and artifact probes. Replace old acceptance status with fresh per-route evidence. | Verify the installed package and ZIP on a desktop and handheld. Recheck dev drift and the round trip below. |
| REL | 18 · W9 | Extend asset verification and version checks. Keep release publication separate from building and testing. | Negative test for a missing asset or wrong digest. Verify the approved download after publication. |
| PF | R1 | Defer InstallationProfile, installation_setup and its selector. Require explicit opt-in and reversible migration. | Two installation roots and two accounts, missing removable drive and rollback. |
| RB | R1 | Defer RetroBat discovery, candidate probes and source snapshots. | No startup walk of disconnected drives. Confirm the chosen installation. |
| RX | R2 | Defer retrobat_inventory and RetroBatExporter. | Resolve ambiguous systems without overwrites. Preserve user XML and roll back partial metadata. |
| RL | R3 / R5 / R6 | Defer RetroBatLauncher, controller arguments and external play monitoring. | Compare direct and frontend launch, including preflight, gamepad handoff and real emulator exit. |
| RS | R4 | Defer RetroBat-specific save roots and adapters. | Distinguish SRAM from core-specific states. Refuse shared writes during play. |
| FE | Later | Keep ES-DE, EmuDeck and generic metadata export separate from both releases. | Fixture preview, conflict, user edits and rollback before enabling writes. |

### Split large files by behavior

The following boundaries apply even when one path touches several groups. Source lines are pinned to the two tips above.

| Old entry point | Target in dev and reason | Test or gate |
| --- | --- | --- |
| sync_core.py default_device_platform at 1801 | PATH. Replace both Linux defaults on first registration only. Preserve an existing device ID, selected user and explicit override. | device_installs, token_bound_device and a second launch against the same device |
| sync_core.py _archive_member_names and _extract_archive at 2583–2616 | ABI. Adapt current 2725–2758 with current Wii U, PS3 and Vita layout rules. Never place an ELF tool in a Windows runtime. | archive_launch, folder_game_archives, bundled_7zz |
| sync_core.py find_standalone_builds at 1472, find_retroarch_executable at 8885 and find_retroarch_dirs at 10847 | PATH. Feed installed, portable and manual candidates into 1587, 9480 and 12062. Preserve core extension selection and existing overrides. | flatpak_launcher_path, core_info_lookup, core_pin_slug and duplicate executable names |
| backend.py _run_timed, _service_status and _emulator_status_combined at 1212, 2942 and 5808 | RPC. Keep a responsive status call on a missing drive. Exclude _schedule_inventory_prewarm for the future RetroBat inventory. | startup timeout fixture, cancellation and a live second RPC |
| backend.py apply_update at 6389 and host.py desktop_host | HOST. Keep update identity tied to the producing package. Do not import the fork-specific default or bind a RetroBat root. | Inspect asset suffix and verify manual update UI on Windows |
| sync_core.py build_standalone_launch_command at 9597 | UI. Retain current 10486 and build_launch_command at 10611. Implement each platform row independently. Keep static key, optional pin and bundle routing distinct. | Per-route tests in parity.tsv, including pinned build removed and fallback to core |
| sync_core.py emulator_process_running at 10502 and is_retroarch_running at 14042 | PROC. Adapt 11723 and 15477 using process identity and real child exit. Guard the writer even after launcher exit. | no_pull_during_play, retroarch_process_detect and independent backend shutdown |
| sync_core.py effective_save_dirs at 10647, invalidate_save_files_cache at 12439 and _download_dir at 19177 | SAVE / SYNC. Reuse directory resolution and invalidation only. Preserve current _download_dir at 22106, channels, state slots and title units. | folder_saves, unit_channels, snapshot_states and a late file after exit |
| backend.py launch_game at 12761 and _launch_retrobat_game at 12955 | RL. The draft returns at 12847 before the sync call at 12900. Keep dev 13314 preflight before resume selection and dispatch. No launcher may proceed on SaveConflictPending. | Withhold spawn until conflict choice. Resume the newly fetched slot, then assert a single upload. |
| backend.py register_installation at 1325 and discover_retrobat_installations at 5078 | PF / RB. Leave frontend settings, exports and their controls out of the first installer. | Clean profile starts without a frontend. Discovery cannot change an existing root. |
| main.cjs startBackend, stopBackend and createTray | BASE / TRAY. Keep native owner handling. Layer tray lifetime separately with optional login and game process isolation. | Exercise startup, occupied port, user exit, backend crash and emulator survival. |

## Emulator gates

[parity.tsv](parity.tsv) separates **25 routes** by desktop, bundled, core and architecture-specific behavior. Each row describes the Linux comparison target and has a sync_core.py function and regression files in app/tests or engine/tests. The two play columns are reserved for actual game evidence. CI, stubs and static mappings cannot close them. A question mark requires investigation. A core-dependent field requires a compatible core and format. External installation describes an existing emulator supplied by the user. Bundle means that RetroDECK supplies the component.

* **P** checks the common launch path with a newer remote save, two divergent saves and a conflict decision before spawn. Separate an in-game save from a core-specific state. Reject an incompatible state without touching the save.
* **Q** plays offline, reconnects, verifies a single upload and checks both branches after concurrent progress. Run the compatible legacy path and the channel path independently. Retain another user's data and the second title on any shared storage.
* **E** verifies launcher handoff, suspend, resume, exit, last-write settling and no remote overwrite during play. For standalone PPSSPP only the busy check and SAVEDATA handling have source support here.
* **W8 evidence** records the commit, OS, architecture, package, emulator/core build, fixture identity, steps, observed outcome and failure for every applicable column. Use synthetic or user-authorized saves. Compare Linux to Windows and make a Windows desktop → RomM → Windows handheld → RomM → desktop round trip. Keep artifacts free of credentials, ROMs and raw saves. Store a relative evidence path only after validation.

[cores.tsv](cores.tsv) lists the 69 distinct candidate keys in the two static core maps at 8194 and 10157. These are candidate mappings. Availability also depends on installed .info metadata, core downloads, overrides and ES-DE selection. At W8 enumerate the actual Linux install and reconcile additional cores, title IDs and extensions. Exercise the common RetroArch checks for every available core, then apply each specific row. A missing Windows asset stays open.

Split the emulator work between PR units 09 and 10, one independently testable change per line below.

1. W3.4 preserves RPCS3 standalone, bundled and core layouts, moved dev_hdd0, disc roots, firmware and add-ons.
2. W3.5 resolves Xenia Canary paths, active user, title IDs and the two-part save.
3. W3.6 isolates xemu HDD data by title. The special hakuX-lr downloader rejects Windows and the x64 guard expects KVM. Track this gap independently of xemu.
4. W3.7 maps Vita3K installation, supported content, firmware, ux0 and title identification. Check first and subsequent launches separately.

Automatic emulator installation at emulator_install_support is Linux-only. A Windows equivalent is open in W3. A core download into a writable standalone installation differs from the fixed RetroDECK core set. ARMSX2 is ARM-specific. Keep these exceptions explicit. A PCSX2 pass cannot demonstrate ARMSX2 coverage.

## Baseline and verification

The original dev commit has **12 successful jobs** across three push workflows. These are upstream runs before W1. The [Ubuntu Python job](https://github.com/rommapp/ludo/actions/runs/51873842052/job/160377073219) logged 122 passing standalone engine files and 392 passing backend tests. All four files that failed on macOS below passed individually in that log. Each of the 36 engine files referenced by parity.tsv has a PASS line. The seven other references point to backend suites. Passing a fixture does not establish that a user played a game.

| Run | Jobs and scope |
| --- | --- |
| [CI](https://github.com/rommapp/ludo/actions/runs/51873842052) | Six Ubuntu jobs covering engine/tests/run.sh, app pytest, desktop production and StrictMode rendering, Decky typecheck and two Sigil builds. |
| [Desktop lifecycle](https://github.com/rommapp/ludo/actions/runs/51873841998) | Ubuntu and Windows with Python 3.11 and Node 22. Includes packaged layout and occupied port. Windows also checks owner loss. |
| [Process locks](https://github.com/rommapp/ludo/actions/runs/51873841966) | Ubuntu and Windows with Python 3.11 and 3.13. Locks, worker ownership, mod import, device installation and autosync replacement. |

Local arm64 macOS checks used Node 26.15.1 and a checkout-local Python 3.13.18 environment. The seven desktop files backend-env, backend-lifecycle, connection-notice, hist-exit, native-input-keymap, version-order and words passed all 36 tests. The nine app suites host_profile, autosync_restart, device_installs, core_mapping, switch_add_ons, ps3_launch_path, wiiu_launch_path, vita_launch_path and xbox360_launch_path passed all 73 tests.

Run engine files as standalone programs. The settings_file, process_lock and switch_mods_import scripts passed 22 tests. Both decky_stdlib scripts passed. Additional passing scripts covered core_pin_slug, latest_state_shared_folder, no_pull_during_play, emulator_install_support and the RetroDECK Cemu, RPCS3 and xemu fixtures.

Four additional engine files failed on the unmodified macOS baseline. Keep these results separate from Windows acceptance.

| File in engine/tests | Observed result |
| --- | --- |
| test_pcsx2_standalone.py | Real paths expanded /var to /private/var. ARM also exposed ARMSX2 where the fixture expects a single PCSX2 option. |
| test_rpcs3_standalone.py | The portable and relocated drive comparisons returned canonical paths through /private/var. |
| test_cemu_standalone.py | The bundled aarch64 7zz is Linux ELF. macOS returned an executable format error. |
| test_retrodeck_vita3k.py | The firmware case produced no command and the fixture sliced None. Title identification requires Sigil. The bundled aarch64 library is Linux ELF. Recheck with a native build before attributing a single cause. |

The draft Windows DLL uses source revision `4d94424`. The current committed pin is `939434f`. W2 must load the x64 build of that pin and exercise the V2 write_at callback on disposable data.

Run `python -m pytest -q app/tests/test_windows_parity.py` from a development checkout. It checks the review groups, two static maps, standalone and bundle coverage, source anchors and referenced test files. At W8 compare the then-current dev tip against this baseline, review new paths and emulator behavior, and rerun the relevant suites. A local artifact is allowed before W8. Public distribution still requires release approval and actual parity evidence.
