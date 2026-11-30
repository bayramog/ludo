# EMU-desmume / #169

Status: **implemented-automated, partial acceptance**. Variant: `nds` (no core).
Dependencies reviewed: #5, #16, #13; existing #9/#12/#145 contracts retained.
See [shared evidence and limitations](../runtime-save-evidence.md).

## Established layout

DeSmuME **0.9.13** writes `<content-stem>.dsv` below effective
`[PathSettings] Battery`; numbered native states are `<content-stem>.ds0`
through `.ds9` below `StateSlots`. Relative paths are module-relative, not
config-relative. The new resolver reads those actual INI fields, refuses
missing/ambiguous directories and accepts only direct `.nds` members.
Arbitrary file states (`States`/`.dst`), slot-2 devices, archive members and
backup/import files are not inferred.

The second pass adds BOM-marked UTF-16 INI fixtures and rejects Python-only
DEFAULT inheritance, linked launch content/ancestors, changed runtime inputs
and configuration changed even during selection. Each operation rechecks the
selected inputs and destination before accessing state/battery storage.

Comparison launcher source redirects battery data to
`<saves>/nds/DeSmuME` and legacy slots to `stateslots` there; with frontend state
monitoring, native slots instead live in the executable's `StateSlots`.
Those are **not assumed 8.3.1 defaults**.

## Acceptance items

| Item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | automated-only | Exact caller identity and generated INI required; source gate 0.9.13, installation/member checks and unknown versions refused. Binary hash/version detection and server mapping remain open. |
| Discover, upload and restore saves without unrelated storage | automated-only | Existing F3 file adapter selects DSV only; basename collisions refused. Fixture pack/restore/backup preserves unrelated files. Application RPC upload and native battery load remain open. |
| State slots, compression, version compatibility or native N/A | automated-only | All ten slot paths tested; native bytes preserved and envelope version/format mismatch refused. Source permits raw/zlib states. Native header/codec/load compatibility remains open; no N/A claim. |
| Windows round trips, active process, offline recovery, Linux transfer | open | Callback-based active-writer and failed-backup tests are automated only. No live runtime, offline RomM or cross-OS pair tested. |
| Fixtures and live evidence for every variant | automated-only | `test_retrobat_runtime_saves.py` covers `nds`; Windows 11 and native execution remain open. |

## Authoritative sources

- [0.9.13 path settings and module-relative resolution](https://github.com/TASEmulators/desmume/blob/release_0_9_13/desmume/src/path.cpp).
- [0.9.13 DSV naming](https://github.com/TASEmulators/desmume/blob/release_0_9_13/desmume/src/mc.cpp).
- [0.9.13 slots, compression and native version checks](https://github.com/TASEmulators/desmume/blob/release_0_9_13/desmume/src/saves.cpp).
- [Comparison launcher generation](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Desmume.Generator.cs).
- [Pinned 8.3.1 inventory](../sources/es_systems-8.3.1.cfg).
