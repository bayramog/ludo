"""Settings Ludo writes into the emulators' own configuration.

One module per emulator says where its settings are and what they are called:
``retroarch`` (every core), ``rpcs3``, ``eden``, ``ryujinx``, ``cemu``,
``shadps4`` and ``vita3k``. The rest is shared:

  * ``files``      reads and changes one value of a settings file, whatever
                   its format, and leaves every other byte alone;
  * ``base``       what an emulator module describes: its Edits;
  * ``apply``      makes the files say what a list of Edits does, and puts
                   back what they said before;
  * ``languages``  the languages, their regions, and this machine's own;
  * ``registry``   which emulators are here, and which one a game starts on;
  * ``language``   the feature itself: the user's choices, applied when they
                   change, and checked again when a game starts or the
                   emulators in use change.

Only the console's language and region are managed today. Another option is
another table and its place in the emulator's module, given to ``apply`` under
its own name, and a module beside ``language`` for the choice, called where that
one is: at a launch (sync_core) and when the emulators in use change (backend).

A game's own settings made while a language is set are the emulator's copied:
they can't be told from the user's choice, and stay when it is put back.

Settings kept in a binary file (the PS2's .nvm, the Xbox's EEPROM, the Xbox
360's xconfig) are left out on purpose.
"""
