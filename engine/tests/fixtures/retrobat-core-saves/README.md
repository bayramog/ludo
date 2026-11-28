# RetroBat core save fixtures

`retroarch-template.cfg` contains only the persistence settings from
[RetroBat 8.3.1](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/retroarch/retroarch.cfg),
not a generated launch config or a live capture. RetroBat contributors retain
copyright; LGPL v3, see `docs/windows/sources/COPYING.LESSER` and `LICENSE`.

Tests supply generated absolute roots and disabled sorting, matching
[`LibRetro.Generator.cs`](https://github.com/RetroBat-Official/emulatorlauncher/blob/38b0f98355d0302e8fac4ba095927ff521bfe9b6/emulatorLauncher/Generators/LibRetro.Generator.cs)
and custom `retroarch.*` values applied last. This launcher source observation
is not proof of the binary bundled in 8.3.1. State paths are supplied rather
than guessed: `EsSaveStatesExtensions.GetSavePath` uses `es_savestates.cfg`,
including its default-core directory override.

All payload bytes are synthetic, not game data or emulator-produced saves.
The batch variants are checked against the pinned support matrix; linked
members, shared containers and contradictory metadata have explicit refusals.
Per-core sources and remaining acceptance are in `docs/windows/status/CORE-*.md`.
