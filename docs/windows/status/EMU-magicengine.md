# EMU-magicengine / #194

**unknown; native save/state implementation remains open.**
Variants: `pcengine`, `supergrafx`. Dependencies reviewed: #5, #16, #13.

The researched generator edits `pce.ini`, setting `[path] saved_games` to
`saves/<system>/magicengine` under the configured launcher save root.
The setting name alone does not prove whether it covers native states,
battery backup or both. Per-game filenames, slots, backup-RAM ownership and
the installed MagicEngine version are unestablished. The author website
could not be retrieved during research; no native feature absence is inferred.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping | open | Config-key research only; actual executable/version, effective config and server mapping unresolved. |
| Per-game discover/upload/restore without shared-data loss | open | `saved_games` is not proof of exclusive game storage; unknown refusal, no backup-RAM bulk restore. |
| State slots, compression, version compatibility / N/A | open | Native names/slots/format/version proof unavailable; no N/A claim. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No runtime/device/account evidence. |
| Per-variant fixtures and live evidence | automated-only | Both manifest variants exercise unknown refusal with untouched unrelated storage; live open. |

Sources: [pinned inventory](../sources/README.md),
[researched MagicEngine generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/MagicEngine.Generator.cs),
[author reference attempted](https://www.magicengine.com/uk_index.php).
See [batch evidence](../native-save-evidence.md) for actual test outcomes and
unverified launcher-release correspondence.
