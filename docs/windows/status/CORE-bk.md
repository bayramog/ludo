# CORE-bk / #31

**Partial: implemented-automated source state naming; disk saves refused.**
Variant: `bk`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/bk_libretro.info)
reports `1.00`, `savestate="serialized"` (not a boolean),
`libretro_saves=false`, and subsystem support.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/bk.md)
incorrectly mark states and subsystems absent relative to the
[pinned emulator source](https://github.com/libretro/bk-emulator/blob/92042a753289cedf05e7e6bd8e75849f83e48966/libretro.c#L863-L905).
`retro_serialize_size` returns `sizeof(current_state)`; serialize copies that
state, and unserialize checks its size, copies it back and dirties the screen.
The table preserves the malformed raw metadata separately and admits only
source-evidenced frontend state naming, not native compatibility.
`RETRO_MEMORY_SAVE_RAM` instead exports `disks_buffer` of `disks_total_size`:
this is concatenated floppy storage, not exclusive cartridge SRAM. It remains
refused, including when the caller asserts `exclusive=True`.
See [shared evidence](../retroarch-core-evidence.md) for reused contracts/fixtures.

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Pin Windows versions and RomM mapping | open | Installed binary/runtime and authoritative BK RomM identity unknown. |
| Battery/states/thumbnails | automated-only | Source-admitted quick/zero/42/auto/PNG fixtures; concatenated floppy SAVE_RAM explicitly refused. No native N/A claim. |
| Roots, overrides, member and containers | automated-only | Exact-member and shared/subsystem refusal fixtures; disk/subsystem memory names and native config open. |
| Windows/Linux transfers | open | No native load or evidenced compatible OS/version pair. |
| Native missing-feature proof | open | Source implements states and disk SAVE_RAM despite stale metadata/docs. Installed DLL/version and disk/member mapping remain unverified. |
