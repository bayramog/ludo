# Ludo on Windows

## Desktop and tray

The desktop window and tray belong to the same Electron instance. **Hide to
tray** keeps the Python backend, current profile, emulator monitor and existing
auto-sync owner alive. Use **Show Ludo**, click the icon or start Ludo again to
restore the same window.

By default the window close button still exits Ludo. Check **Close to tray** in
the tray menu to hide on close for this run. **Quit Ludo** and the in-app Exit
command always quit. If the tray cannot be created, the close button still exits.

Games launched by the Electron-owned Windows backend explicitly leave its
kill-on-close job. Helpers remain in that job. A parent job can refuse this launch.
Ludo then reports a launch failure. No Windows service or startup entry is needed.

While Desktop is running, Windows samples emulator processes once per second.
The monitor waits for two seconds of absence before announcing a close, allowing
a launcher to hand off to another recognized executable. A replacement that
takes longer may look like another session. Returning to the emulator menu
does not end the process. A running emulator of the same kind still holds its saves.

Full exit stops the monitor. If the game exits later, the next connection uses
the existing save reconciliation. Play time resumes after a restart only when
the persisted emulator kind, PID and creation time match a single live process.
There is no guarantee of an immediate upload while Desktop is closed.

## Optional Xbox Game Bar widget

Build `Ludo.GameBar.csproj` separately on Windows in Visual Studio 2022 with the
UWP workload, Windows 10 SDK 19041 and the x64 target. Restore NuGet packages.
Use Debug for local development and Release (.NET Native) for testing on a PC
without the development frameworks. The source project contains no signing key.
For a signed development package, use a trusted development certificate whose
subject matches the manifest publisher. Changing the package identity requires
updating `PACKAGE_FAMILY` in the desktop bridge and running the contract test.

The Desktop backend lifecycle workflow builds and validates both configurations.
Only pushes to `bayramog/ludo` branch `feat/windows-gamebar-build` retain the
unsigned x64 Release artifact for one day. Match the commit SHA and run attempt
in its name to the successful Release job. After extraction, check both files
against `SHA256SUMS` before signing. Signing changes the MSIX hash.

`Dependencies.xml` comes from the packaged manifest. Compare its target Windows
version and framework requirements with the test user's registered packages.
Check the name, publisher, minimum version, x64 or neutral architecture and
package status. Framework installers and certificates are not included.

After deploying the widget locally, start Ludo Desktop, press Win+G and select
**Ludo** from the widget menu. The widget reads a small status snapshot from its
own LocalState. The unpackaged Desktop host checks for that folder in the current
Windows user's package data. Desktop does not create a package folder. Confirm
the installed package family matches `Ludo.GameBar_fm251yj0qyw6g` on the test PC.

The only published fields are protocol version, session ID, UTC timestamp in
milliseconds and one state. The widget rejects a snapshot older than 15 seconds.
**Show Ludo Desktop** writes the current session ID to a one-shot request file.
This value prevents stale requests across restarts. It is not an authentication
credential. Only showing an existing window is supported. No API address, RomM
credentials, save data, titles or paths are shared. The widget cannot perform
a sync or choose a conflict resolution.

The four package images derive from the repository's `assets/icons/romm_icon.png`.
Logo44, StoreLogo and Logo150 use 44, 50 and 150 pixels respectively. Splash uses
a 180-pixel icon centered on a 620 by 300 background.

## Windows acceptance

Use an isolated profile, a disposable game and a test RomM save.

1. Run `python desktop/tests/windows_process_tree.py` with the checkout's
   installed engine. Exercise normal quit, owner loss, stalled shutdown and
   forced backend loss. Check that only the fixture emulator survives.
2. Run `python engine/tests/test_windows_sessions.py` and
   `node --test desktop/tests/windows-desktop.test.mjs` from the repository root.
3. Launch Eden. Hide and restore Ludo from the tray, widget and a second launch.
   Verify the window and backend PIDs stay unchanged. Check a handoff and two
   simultaneous Eden processes. Confirm there is no restore while a save is in use.
4. Close the final emulator during another sync. Check that the final local
   change reaches the server exactly once. Test with a pending conflict too.
5. Repeat with full Desktop exit and forced loss of the test instance. Confirm
   the game survives, helper processes exit, and the widget becomes unavailable.
   Relaunch before and after game exit and verify reconciliation and play time.
6. Test with no widget installed, a stale request, an unavailable backend and
   Windows sign-out. Confirm the tray never traps the application on shutdown.
