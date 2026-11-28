# RetroBat launcher contract fixtures

These are small, hand-authored **schema fixtures**, not a captured installation
or evidence of a working emulator/controller. Based on RetroBat 8.3.1:

- [es_systems.cfg](https://github.com/RetroBat-Official/retrobat/blob/8.3.1/system/templates/emulationstation/es_systems.cfg)
- [emulatorLauncher.cfg](https://github.com/RetroBat-Official/retrobat/blob/8.3.1/system/templates/emulationstation/emulatorLauncher.cfg)

`pico8` deliberately checks exclusion despite being declared as console hardware.
The game-info file contains one game, not a whole frontend library. Controller
assignments are fabricated SDL-shaped values; tests never enumerate user devices.

Launcher parser/override cross-check:
[Program.cs at 2b713647](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Program.cs).
That source revision is a contract reference, **not** proof that the 8.3.1
binary behaves identically. A versioned device capture is still required.
