# EMU-snes9x / #220

Status: **implemented-automated, acceptance partial**. Variants: `snes`,
`snes-msu1`. No Windows emulator was executed; this is not a support claim.
Dependencies: #5, #16, #13; existing installation, launch and artifact contracts
are reused without changing Linux desktop or Decky dispatch.

## Established facts

The [8.3.1 launcher generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Snes9x.Generator.cs)
selects `snes9x-x64.exe`, falling back to `snes9x.exe`, and writes
`snes9x.conf` section `Settings\Win\Files`: `Dir:SRAM` to
`<effective launcher saves>/<system>` and `Dir:Savestates` to
`<effective launcher saves>/<system>/snes9x/sstates`.
Generation can fail or be bypassed: the resolver reads the **actual config**,
including absolute/relative overrides; missing/empty keys never use guessed roots.

[Snes9x 1.63 Windows source](https://github.com/snes9xgit/snes9x/blob/1.63/win32/wsnes9x.cpp)
uses the content stem plus `.srm`, and numbered state extensions `.000` through
`.099`; `.oops` is a separate recovery file, not an ordinary slot.
[Slot bounds](https://github.com/snes9xgit/snes9x/blob/1.63/win32/wsnes9x.h)
are ten banks of ten slots.
[Directory resolution](https://github.com/snes9xgit/snes9x/blob/1.63/win32/win32.cpp)
is executable-relative, not the caller's CWD. The native source version is
naming evidence, not proof of the patched binary shipped by RetroBat.

## Acceptance evidence

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, game identity and RomM mapping, every variant | automated-only | Both systems resolve actual config through `retrobat_saves.file_adapter`; exact installation/member/native versions are required. Installed binary hash/version and actual RomM platform/file mapping remain open. |
| Discover/upload/restore owned saves without unrelated data | automated-only | Existing `FileSaveAdapter` discovers, packs and restores one `.srm`; explicit exclusive basename ownership is mandatory. Colliding library names/shared storage have no default fallback. Network upload and backend runtime wiring remain open. |
| State slots, compression and version compatibility | automated-only | Slots 0, 9, 10, 99 are exercised for both systems; invalid/auto slots refused. Opaque bytes survive envelope packing unchanged; different native/core versions and OS are refused. Native codec/load compatibility remains open; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | Callback-active rejection and failed replacement retaining original/backup are fixture evidence only. Windows ownership detection, offline/backend behavior, actual loading and Linux transfer remain untested. |
| Fixtures and live evidence for every variant | automated-only | `RetroBatEvidenceTests` in `engine/tests/test_save_adapters.py` covers both variants. Live evidence is absent. |

The adapter is a shared-engine entry point, **not** registration of a working
backend emulator integration. Global installation capabilities remain unchanged.
Use resolved #12 installation and #16 launch facts, establish exclusive ownership,
then bind #13 `SaveIdentity`. Never derive a RomM mapping from a basename alone.
For rollback, close the emulator and copy the unique `.backup-*` beside the
artifact back to its original name; retain that backup until a successful native
load. Fixture recovery is not power-loss/NTFS durability evidence.

Verification and batch limitations: [batch evidence](emu-b4-evidence.md).
