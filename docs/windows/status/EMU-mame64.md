# EMU-mame64 / #195

**unknown; driver/software ownership and native save/state implementation open.**
Dependencies reviewed: #5, #16, #13.

All 46 listed variants have an unknown-refusal fixture:

| Manifest variants | Native contract status |
| --- | --- |
| adam: adam; advision: advision; apfm1000: apfm1000 | unknown |
| apple2; apple2gs; aquarius: aquarius; arcadia: arcadia | unknown |
| archimedes: archimedes; astrocade: astrocde; atom: atom | unknown |
| bbcmicro: bbcmicro; camplynx: camplynx; casloopy: casloopy | unknown |
| cave; cdi: cdi; coco: coco; crvision: crvision | unknown |
| electron: electron; fm7: fm7; fmtowns: fmtownsux | unknown |
| gamate: gamate; gamecom: gamecom; gamepock: gamepock; gmaster: gmaster | unknown |
| gp32: gp32; gw; lcdgames: lcdgames; mame | unknown |
| megaduck: megaduck; model2; neogeo64; neogeo: neogeo | unknown |
| odyssey2: videopac; pegasus: pegasus; pv1000: pv1000; scv: scv | unknown |
| segastv; supracan: supracan; ti99: mame64; tutor: tutor | unknown |
| tvgames: tvgames; vc4000: vc4000; vg5k: vg5k; vsmile: vsmile | unknown |
| xegs: xegs; zinc | unknown |

The researched generator supplies command-line `-state_directory` pointing
to `saves/mame/states` and `-nvram_directory` to `saves/mame/nvram`, based on
its configured save root. These are **not** `saves/<frontend system>` for
every variant. MAME's manual establishes that command-line values override
INI layers, relative paths use the runtime working directory, and system,
parent, BIOS and driver INIs participate in configuration.

The selected frontend system/core is insufficient to identify the resolved
MAME machine, software-list member, slot/media and writable devices.
Machine NVRAM may be shared across software; CHDs, disks and cards cannot be
restored wholesale. `state_name` and actual native save capability need
driver/version-specific binding. Second-pass source research at MAME 0.280
settles relative state naming: `<state_directory>/<expanded state_name>/<slot>.sta`.
`state_name` defaults to `%g` (the running machine basename), and `%d_<device>`
uses a mounted image basename or falls back to `%g` when unavailable/ambiguous.
An absolute state filename bypasses both directory and template. Slots here
are user-selected names, not a proven universal numeric range.
These facts do not resolve this installation's machine/software identity or
per-driver state capability. Neither one generic MAME path nor a ROM ZIP
stem proves all 46 systems have exclusive game states or support native states.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping per variant | open | Directory/precedence research only; actual binary/version, machine/software/slot identity and server mappings absent. |
| Per-game discover/upload/restore without shared-data loss | open | No driver/device-aware ownership adapter; explicit unknown refusal for all variants, no NVRAM/HDD/CHD bulk copying. |
| State slots, compression, version compatibility / N/A | open | 0.280 source settles template/relative filename behavior; actual driver flags, mounted-device expansion, native format/version pairs unverified; no per-driver N/A proof. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No Windows runtime/device/account or cross-OS evidence. |
| Per-variant fixtures and live evidence | automated-only | All 46 pinned variant selections exercised with unrelated-storage preservation; live open individually. |

Sources: [pinned inventory](../sources/README.md),
[researched MAME generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/Mame64.Generator.cs),
[MAME universal options](https://docs.mamedev.org/commandline/commandline-all.html),
[MAME configuration precedence](https://docs.mamedev.org/advanced/multiconfig.html).
[MAME 0.280 filename construction](https://github.com/mamedev/mame/blob/mame0280/src/emu/machine.cpp)
(`get_statename`, `compose_saveload_filename`) is a research pin, not the
deployed Windows version. No generic machine-directory adapter was enabled.
The manuals are current documentation, not an installed version pin.
See [batch evidence](../native-save-evidence.md) for fixture commands and
verification limitations. Generic MAME support is deliberately not promoted.
