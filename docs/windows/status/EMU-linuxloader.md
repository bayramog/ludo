# EMU-linuxloader / #192

**unknown; scope and native save/state implementation remain open.**
Variant: `lindbergh`. Dependencies reviewed: #5, #16, #13.

The pinned inventory explicitly classifies this loader as review-needed:
a hardware label does not establish that every title is in-scope hardware
emulation. Upstream Lindbergh loader describes a Linux runtime; that is not
proof of the RetroBat Windows selection's executable/version, configuration,
save storage, state support or how it launches. No whole game-directory,
HDD image or userdata fallback is permitted.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping | open | Title-specific scope, actual Windows launcher/runtime and explicit server mapping unresolved. |
| Per-game discover/upload/restore without shared-data loss | open | No authoritative Windows effective output/ownership contract; explicit unknown refusal. |
| State slots, compression, version compatibility / N/A | open | Native state existence unverified; loader label alone is not versioned N/A proof. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No device/title/account/runtime evidence. |
| Per-variant fixtures and live evidence | automated-only | `lindbergh/linuxloader` unknown-refusal fixture; live and title-scope evidence open. |

Sources: [pinned inventory](../sources/README.md),
[shared inventory scope rationale](../../../engine/romm_sync_engine/retrobat_inventory.py),
[upstream loader](https://github.com/lindbergh-loader/lindbergh-loader).
See [batch evidence](../native-save-evidence.md). Native games remain excluded;
this work does not broaden scope or claim that Linux software cannot run via
an as-yet-unverified Windows integration.
