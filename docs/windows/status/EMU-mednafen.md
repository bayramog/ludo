# EMU-mednafen / #197

**unknown; native effective naming/identity and save/state wiring remain open.**
Dependencies reviewed: #5, #16, #13.

| Brief variants | Native contract status |
| --- | --- |
| apple2: apple2; gamegear: gg; gb: gb; gba: gba; gbc: gb | unknown |
| lynx: lynx; mastersystem: mastersystem; megadrive: megadrive; nes: nes | unknown |
| ngp: ngp; ngpc: ngp; pcengine: pce; pcenginecd: pce; supergrafx: pce | unknown |
| pcfx: pcfx; psx: psx; saturn: saturn; segastv: saturn | unknown |
| snes: snes; wswan: wswan; wswanc: wswan | unknown |

The pinned manifest differs from the brief: `gbc` declares core `gbc`, and
mastersystem, megadrive, nes, saturn and segastv declare no core. Tests cover
the 21 pinned variants and all six brief-only alternatives explicitly; none
is silently translated into a known save capability.

The researched generator runs `mednafen.exe`, edits `mednafen.cfg` and
proposes `filesys.path_sav=saves/<system>` and
`filesys.path_state=saves/<system>/mednafen/sstates`.
The authoritative 1.32.1 manual specifies customizable
`filesys.fname_sav=%f.%M%x`, `filesys.fname_state=%f.%M%X` and
`filesys.state_comp_level` (gzip/deflate; `-1` disables its wrapping).
The base directory can be overridden by `MEDNAFEN_HOME`/`HOME`; per-game
configuration and content-derived identity matter. The `%x` requirement
explicitly warns that games may create multiple save files.

Therefore ordinary content-stem copying is unsafe. Module-specific content
hash/disc identity, template token expansion, effective overrides and shared
memory/backup-card ownership must be resolved before adapting files. PSX,
Saturn, computer disks and backup storage must not be bulk-restored merely
because a path was found. Actual installed version and cross-OS compatibility
remain unverified.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping per variant | open | 1.32.1 documentation and proposed paths only; actual config/identity, variant discrepancies and server mappings unresolved. |
| Per-game discover/upload/restore without shared-data loss | open | Filename-template/module ownership implementation absent; explicit unknown refusal for all selections, no cards/disk copying. |
| State slots, compression, version compatibility / N/A | open | Native state existence documented generally, but per-module templates/slots/codec/version pairs unvalidated; no per-variant N/A claim. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No Windows runtime/device/account or tested cross-OS pairs. |
| Per-variant fixtures and live evidence | automated-only | 21 pinned variants plus six brief discrepancies refuse unknown layouts without writes; live open individually. |

Sources: [pinned inventory](../sources/README.md),
[Mednafen manual, valid as of 1.32.1](https://mednafen.github.io/documentation/),
[researched generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/Mednafen.Generator.cs).
See [batch evidence](../native-save-evidence.md) for source-release uncertainty,
fixture execution and actual verification failures.
