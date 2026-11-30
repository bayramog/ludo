# EMU-gopher64 / #181

Status: **implemented-automated, partial acceptance**. Variant: `n64`, no core.
Dependencies: #5, #16, #13; existing #9/#12/#145 contracts retained.
[Shared evidence](../runtime-save-evidence.md).

The pinned template is under `portable_data/config/config.json`; it does not
establish per-game save naming. Comparison launcher creates `portable.txt`,
uses native `portable_data/data/saves`, and copies saves to/from
`<saves>/n64/gopher64` by timestamps. Native states live in
`portable_data/data/states` with frontend monitoring. Choosing one mirror
without understanding this lifecycle can resurrect stale progress. Native
game identity, save components and state naming require native version evidence.

## Established native portable subset (second pass)

The resolver is source-gated to **Gopher64 1.1.42**, not an assertion that this
version ships in RetroBat 8.3.1. It requires executable-relative `portable.txt`
and effective `portable_data/config/config.json`. Native states live in
`portable_data/data/states/<prefix>-<HASH>.state<slot>`, not in a guessed
frontend mirror. HASH is uppercase SHA-256 of the complete big-endian ROM.
Prefix is the UTF-8 header title at bytes `0x20..0x34`, stripped to ASCII
letters/digits/underscore/space/hyphen and trimmed. An empty or invalid UTF-8
title uses the three-byte game ID at `0x3B..0x3E`; IDs containing NUL use `UNK`.
These facts come from the native source, not shortcut filenames.

The explicit API supports only direct `.z64` content with the big-endian
`80 37 12 40` header, at least `0x1000` bytes, and selected slots 0-9. The
native slot field is `u32`; **0-9 is this resolver's conservative subset, not a
claim that the native runtime has exactly ten slots**. Duplicate content/native
filenames refuse even when launch members have different names. Every resolved
member plus the portable marker is revision/link checked during operations.
Archives, alternate byte orders, nonportable roots and later versions refuse.

Native state files are ZIP archives with Zstd-compressed `device`, `saves`,
`rdp_state` and `ra_state` members and postcard-serialized state/save data.
The F3 file adapter preserves opaque bytes; it does not validate that ZIP,
postcard schema or in-emulator loading. Exact envelope/build identity and
same-OS restrictions remain. No frontend timestamp/mirror synchronization
is implemented or claimed; application auto-sync stays open.

Native save sets include `.eep`, `.sra`, `.fla`, `.mpk`, `.img` and `.romsave`
under portable `data/saves`, using the same prefix/hash. SD images, transfer-pak
data and multi-component save ownership require separate format/owned-set
evidence, so saves remain explicitly refused.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | automated-only | n64 variant, native header/hash identity, portable marker/config path and 1.1.42 source gate tested; actual binary/hash, server mapping and launcher mirrors open. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | Explicit save refusal; no broad portable-data/mirror copy. Per-game components and mirror ownership remain open. |
| State slots/compression/version compatibility or native N/A | automated-only | Native portable filename and resolver slots 0-9 covered; exact-byte round trip and duplicate/byte-order/marker refusals tested. ZIP/Zstd/postcard/native-load compatibility remains open. |
| Windows round trips/process rejection/offline/Linux transfer | open | No native Windows or compatible Linux pair. |
| Fixtures and live evidence per variant | automated-only | Pinned n64 variant, save/nonportable state refusal and direct portable state fixtures covered; frontend mirror and live Windows evidence open. |

Sources: [8.3.1 portable config](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/gopher64/portable_data/config/config.json),
[comparison generator and mirror copies](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Gopher64.Generator.cs),
[pinned inventory](../sources/es_systems-8.3.1.cfg).

Versioned native sources:
[1.1.42 portable roots](https://github.com/gopher64/gopher64/blob/v1.1.42/src/ui.rs),
[config filename](https://github.com/gopher64/gopher64/blob/v1.1.42/src/ui/config.rs),
[header title, save components, state filenames and ZIP/Zstd](https://github.com/gopher64/gopher64/blob/v1.1.42/src/ui/storage.rs),
[game ID and uppercase SHA-256](https://github.com/gopher64/gopher64/blob/v1.1.42/src/device/cart/rom.rs),
[slot filename updates](https://github.com/gopher64/gopher64/blob/v1.1.42/src/ui/video.rs),
[state members and postcard serialization](https://github.com/gopher64/gopher64/blob/v1.1.42/src/savestates.rs).
