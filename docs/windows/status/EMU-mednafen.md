# EMU-mednafen / #197

**implemented-automated, partial; explicit filename overrides only.**
Dependencies reviewed: #5, #16, #13.

| Brief variants | Native contract status |
| --- | --- |
| gamegear: gg; gb: gb; gbc: gbc | `.sav`; states 0-9 |
| gba: gba | `.sav`, `.eep`; states 0-9; `.type` selection hint not transferred |
| mastersystem; megadrive; nes | `.sav`; states 0-9; pinned empty core labels retained |
| ngp: ngp; ngpc: ngp | `.flash`; states 0-9 |
| wswan: wswan; wswanc: wswan | `.sav`, optional `.flash`; states 0-9 |
| lynx: lynx; pcengine: pce; supergrafx: pce; snes: snes | States 0-9; complete battery inventory open |
| apple2: apple2; pcenginecd: pce; pcfx: pcfx; psx: psx; saturn; segastv | Explicit unknown refusal; disk/disc/module ownership unresolved |

The brief and pin both declare `gbc: gbc`. The first pass incorrectly described
that as a discrepancy and tested `gbc: gb`; this is now an invalid-core
regression case, not a brief variant. The actual five discrepancies are
mastersystem, megadrive, nes, saturn and segastv: the pin declares no core.
All 21 pinned variants and the five brief-only alternatives are tested; aliases
are not silently translated into capability.

The researched generator runs `mednafen.exe`, edits `mednafen.cfg` and
proposes `filesys.path_sav=saves/<system>` and
`filesys.path_state=saves/<system>/mednafen/sstates`.
The authoritative 1.32.1 manual specifies default
`filesys.fname_sav=%f.%M%x`, `filesys.fname_state=%f.%M%X` and
`filesys.state_comp_level` (gzip/deflate; `-1` disables its wrapping).
The source's `MDFN_MakeFName` first tries a legacy unhashed filename under `%M`,
then inserts the game hash if that path is absent. A file MD5 is not necessarily
the module's game hash. Neither default template is resolved by this adapter.

The second-pass adapter requires caller-established 1.32.1 and effective
`mednafen.cfg` with **both explicit** `filesys.fname_sav=%f.%x` and
`filesys.fname_state=%f.%X`, plus absolute `filesys.path_sav/path_state`.
It never changes those settings or falls back to those templates. `%f` is the
loaded file base; `%x` retains module component extensions; `%X` replaces the
last character of `mcs` with the selected slot, producing `.mc0` through `.mc9`.
Only the direct cartridge extensions in the shared table are admitted.
Archives, playlists, disc/computer variants and all other templates are refused.

The 1.32.1 module descriptors register `StateAction` for the 15 admitted
variants. Module save call sites establish GB/SMS/GG/MD/NES `.sav`,
GBA `.sav`/`.eep`, NGP `.flash`, and WonderSwan `.sav`/`.flash`.
WonderSwan's `.sav` includes cartridge EEPROM/SRAM; `.flash` is conditional
WonderWitch cartridge storage, not the machine's complete user profile.
These components are independent envelopes, not an atomic complete-game save.
Existing/shared PSX/Saturn cards, firmware and disks are never copied.
Installed version, effective module/per-game/command-line overrides, complete
ownership and server identity must still be supplied by the caller.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping per variant | automated-only | Official 1.32.1 source and explicit override fixtures; actual binary, effective module/override selection and server mappings open. |
| Per-game discover/upload/restore without shared-data loss | automated-only | Eleven variants have source-defined component mappings and envelope round trips; all 15 state variants refuse ambiguous ownership. Native default templates, complete batteries for four variants, cards/disks and production RomM wiring open. |
| State slots, compression, version compatibility / N/A | automated-only | All 15 admitted variants exercise slots 0-9; compression levels -1..9 preserve opaque bytes. Native codec/load validation, autosave `.mca`, arbitrary states and cross-version/OS pairs open; no N/A claim. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No Windows runtime/device/account or tested cross-OS pairs. |
| Per-variant fixtures and live evidence | automated-only | All 21 pinned variants: 15 state mappings, six refusals; all components and numbered slots exercised, plus five actual brief discrepancies refused. Live open individually. |

Sources: [pinned inventory](../sources/README.md),
[Mednafen manual, valid as of 1.32.1](https://mednafen.github.io/documentation/),
[official 1.32.1 source archive](https://mednafen.github.io/releases/files/mednafen-1.32.1.tar.xz),
[researched generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/Mednafen.Generator.cs).
Archive SHA-256: `de7eb94ab66212ae7758376524368a8ab208234b33796625ca630547dbc83832`.
Relevant archive paths: `Documentation/fname_format.txt`, `src/general.cpp`,
`src/state.cpp`, `src/gb/gb.cpp`, `src/gba/GBA.cpp`, `src/sms/cart.cpp`,
`src/md/cart/cart.cpp`, `src/nes/cart.cpp`, `src/ngp/neopop.cpp`,
`src/wswan/memory.cpp`, and module descriptors in `src/{gb,gba,sms,md,nes,
ngp,wswan,lynx,pce,snes}`. Source is cited, not vendored.
See [batch evidence](../native-save-evidence.md) for current verification and
the opt-in/production boundary.
