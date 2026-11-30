# EMU-openmsx / #203

**unknown; machine/media-aware save/state implementation remains open.**
Variants: `colecovision`, `msx1`, `msx2`, `msx2+`, `msxturbor`.
Dependencies reviewed: #5, #16, #13.

The researched generator launches `openmsx.exe`, inspects/sets user-level
`OPENMSX_HOME`, uses configured `bios/openmsx` storage and generates settings
and Tcl scripts. With frontend state monitoring it uses
`bios/openmsx/savestates` as the emulator repository and a separately selected
shared repository. Those launcher side effects are research only; no user
environment or emulator settings were modified here.

The upstream manual documents separately inserted ROMs, disks, tapes, HDD/SD
interfaces and machine configuration. Machine SRAM or writable disk storage
is not necessarily owned by one frontend game. Effective home/environment,
extensions, Tcl state names and media identity are unresolved for this
Windows installation. No machine/HDD/SD directory is copied wholesale.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping per variant | open | Home/repository research only; installed version, machine/media configuration and server mappings needed. |
| Per-game discover/upload/restore without shared-data loss | open | Machine SRAM and writable media require evidenced ownership/format-aware adapters; explicit unknown refusal. |
| State slots, compression, version compatibility / N/A | open | Native state existence is documented generally; Tcl/monitor names and actual versions unvalidated per variant; no N/A claim. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No runtime/device/account evidence. |
| Per-variant fixtures and live evidence | automated-only | All five variants refuse unknown layouts and preserve unrelated storage; live open individually. |

Sources: [pinned inventory](../sources/README.md),
[upstream manual](https://openmsx.org/manual/user.html),
[researched generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/OpenMSX.Generator.cs),
[state monitor](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/Openmsx.SaveStatesMonitor.cs).
See [batch evidence](../native-save-evidence.md) for exact verification and
unverified shipped-launcher correspondence.
