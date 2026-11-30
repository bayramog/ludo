# RetroBat 8.3.1 discovery fixtures

`es_systems-launcher.cfg` is the separate hand-authored launcher schema fixture
for #16, including excluded `pico8`. `gameinfo.xml` and the controller values
are synthetic, not a captured installation. Launcher parser cross-check:
`RetroBat-Official/emulatorlauncher@2b713647a29747d7838c66d77abbad95f928028b`.
Neither reference revision proves the behavior of a live 8.3.1 binary.

Reduced real template data from RetroBat tag `8.3.1`, commit
`ec36b1310a72c9ba5cd159525f96bbf0246170aa`:

- [emulatorLauncher.cfg](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/emulatorLauncher.cfg): home, BIOS, saves and screenshots entries.
- [es_systems.cfg](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/es_systems.cfg): SNES path and complete emulator/core inventory; display, extension and command fields omitted.
- [es_settings.cfg](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/es_settings.cfg): three existing boolean settings.

These are source-template fixtures, not captures from a live installation.
Tests create dummy executable files and explicitly synthetic game/user overrides.
The inventory does not claim emulator support.

Launcher behavior was examined at source revision:
`RetroBat-Official/emulatorlauncher@38b0f98355d0302e8fac4ba095927ff521bfe9b6`.
[Program.cs](https://github.com/RetroBat-Official/emulatorlauncher/blob/38b0f98355d0302e8fac4ba095927ff521bfe9b6/emulatorLauncher/Program.cs)
imports global, system, sanitized game basename, then command-line overrides.
[ConfigFile.cs](https://github.com/RetroBat-Official/emulatorlauncher/blob/38b0f98355d0302e8fac4ba095927ff521bfe9b6/EmulatorLauncher.Common/FileFormats/ConfigFile.cs)
uses case-insensitive keys and launcher-relative folder lookup.
[SystemDefaults.cs](https://github.com/RetroBat-Official/emulatorlauncher/blob/38b0f98355d0302e8fac4ba095927ff521bfe9b6/emulatorLauncher/Common/SystemDefaults.cs)
uses embedded configgen YAML when choices are missing, **not** the frontend
inventory's first/default core. The resolver rejects these unevidenced
defaults; tests supply synthetic choices and exercise precedence over them.
This source revision is **not proof of the binary bundled in 8.3.1**; live
version/hash and behavior comparison remain required.
