"""Read-only RetroBat inventory contracts; not launch or support detection."""

from collections import Counter
import hashlib
import json
import xml.etree.ElementTree as ET


PINNED_TAG = "8.3.1"
PINNED_COMMIT = "ec36b1310a72c9ba5cd159525f96bbf0246170aa"
PINNED_SHA256 = "ab9ddf3a05cc93d3d1b54f0d47e4e9796c0e3bb226857c45501f0422e5bc476a"
SOURCE_URL = (
    "https://github.com/RetroBat-Official/retrobat/blob/"
    f"{PINNED_COMMIT}/system/templates/emulationstation/es_systems.cfg"
)

_NATIVE = {"amazon", "steam", "gog", "epic", "eagames", "windows", "recomp", "flash"}
_FANTASY = {"pico8", "tic80", "wasm4", "lowresnx", "vircon32"}
_REVIEW = {
    "singe": "Mixed laserdisc emulation and Singe game engines; review each title, exclude source ports.",
    "exodos": "Shortcut collection; prove each title uses hardware emulation, not a native host game.",
    "exowin3x": "Shortcut collection; prove guest hardware emulation and isolate guest saves.",
    "exowin9x": "Shortcut collection; prove guest hardware emulation, exclude native host launches.",
    "teknoparrot": "Mixed arcade loaders; distinguish hardware emulation from native game execution per title.",
    "lindbergh": "Arcade Linux loaders; hardware label alone does not prove emulation.",
}
_REVIEW_BACKENDS = {
    "singe2": "Singe engine may execute source ports/native games; review title-specific hardware emulation.",
    "teknoparrot": "Arcade loader is not proof of hardware emulation; review each title.",
    "linuxloader": "Linux arcade loader is not proof of hardware emulation; review each title.",
    "exodos": "Collection shortcut may launch a native game; verify guest hardware emulation per title.",
}


def _scope(name, hardware):
    name = name.casefold()
    if name in _NATIVE:
        return "excluded", "Native games, storefronts, recompilations and web runtimes are outside scope."
    if name in _FANTASY:
        return "excluded", "Fantasy consoles are outside the approved hardware-emulation scope."
    if hardware == "port":
        return "excluded", "Source port or native game engine, not hardware emulation."
    if hardware == "pinball":
        return "excluded", "Pinball simulator/native game is outside scope."
    if hardware in (None, "system", "MESS"):
        return "excluded", "Utility, placeholder or non-launchable collection."
    if name in _REVIEW:
        return "review-needed", _REVIEW[name]
    if hardware in {"console", "portable", "computer", "arcade", "extension"}:
        return "included", "Hardware emulation inventory; no runtime or save/state support claim."
    return "review-needed", f"Unreviewed hardware category: {hardware!r}."


def _xml_value(element):
    return {
        "tag": element.tag,
        "attributes": dict(sorted(element.attrib.items())),
        "text": (element.text or "").strip(),
        "children": [_xml_value(child) for child in element],
    }


def parse_manifest(raw, *, require_pin=False):
    """Preserve manifest order, duplicate system rows and every backend/core."""
    if require_pin and hashlib.sha256(raw).hexdigest() != PINNED_SHA256:
        raise ValueError("Manifest differs from reviewed RetroBat 8.3.1; review before changing the pin.")
    root = ET.fromstring(raw)
    if root.tag != "systemList" or any(s.tag != "system" for s in root):
        raise ValueError("Expected a RetroBat systemList containing only systems.")
    if not len(root):
        raise ValueError("Empty RetroBat manifest.")
    seen = Counter()
    systems = []
    for element in root:
        name = element.findtext("name")
        if not name or name != name.strip():
            raise ValueError("Missing or whitespace-padded system name.")
        seen[name] += 1
        system_id = name if seen[name] == 1 else f"{name}#{seen[name]}"
        hardware = element.findtext("hardware")
        scope, reason = _scope(name, hardware)
        variants = []
        backend_seen = set()
        for backend in element.findall("./emulators/emulator"):
            emulator = backend.get("name")
            if not emulator or emulator != emulator.strip() or emulator in backend_seen:
                raise ValueError(f"{system_id}: missing, whitespace-padded or duplicate emulator name.")
            backend_seen.add(emulator)
            cores = backend.findall("./cores/core")
            core_seen = set()
            for core in cores or [None]:
                core_name = (core.text or "").strip() if core is not None else None
                if core_name == "" or core_name in core_seen:
                    raise ValueError(f"{system_id}/{emulator}: empty or duplicate core.")
                core_seen.add(core_name)
                variant_scope, variant_reason = scope, reason
                tracking_id = f"CORE-{core_name}" if emulator == "libretro" else f"EMU-{emulator}"
                if emulator == "libretro" and core_name is None:
                    tracking_id = None
                    if scope != "excluded":
                        variant_scope = "review-needed"
                        variant_reason = "Manifest declares libretro without a core; cannot assign a CORE issue."
                elif scope == "included" and emulator in _REVIEW_BACKENDS:
                    variant_scope, variant_reason = "review-needed", _REVIEW_BACKENDS[emulator]
                variants.append({
                    "id": f"{system_id}/{emulator}" + (f"/{core_name}" if core_name else ""),
                    "emulator": emulator,
                    "core": core_name,
                    "emulator_attributes": dict(backend.attrib),
                    "core_attributes": dict(core.attrib) if core is not None else {},
                    "tracking_id": tracking_id,
                    "scope": variant_scope,
                    "scope_reason": variant_reason,
                    "native_save": "unknown",
                    "native_savestate": "unknown",
                    "capability_reason": "Manifest enumerates launch options, not native save/state capabilities.",
                    "capability_sources": [],
                    "runtime_version": None,
                    "live_evidence": [],
                })
        if not variants and scope == "included":
            scope, reason = "review-needed", "Hardware row has no declared backend; no variant can be selected."
        systems.append({
            "id": system_id,
            "system": name,
            "name": element.findtext("fullname"),
            "hardware": hardware,
            "scope": scope,
            "scope_reason": reason,
            "frontend_platform": element.findtext("platform"),
            "frontend_platform_tokens": [
                token.strip() for token in (element.findtext("platform") or "").split(",") if token.strip()
            ],
            "romm_platform_id": None,
            "romm_mapping_status": "unverified; explicit server metadata selection required",
            "path": element.findtext("path"),
            "extensions": (element.findtext("extension") or "").split(),
            "command": element.findtext("command"),
            "variants": variants,
            "manifest_fingerprint": hashlib.sha256(
                json.dumps(_xml_value(element), sort_keys=True).encode("utf-8")
            ).hexdigest(),
        })
    if len({s["id"] for s in systems}) != len(systems):
        raise ValueError("Duplicate inventory IDs.")
    variant_ids = [v["id"] for s in systems for v in s["variants"]]
    if len(set(variant_ids)) != len(variant_ids):
        raise ValueError("Duplicate variant IDs.")
    return systems


def select_system(systems, selector, *, aliases=None):
    """Aliases are explicit user mappings to inventory IDs, never frontend tokens."""
    target = (aliases or {}).get(selector, selector)
    if aliases and selector in aliases:
        matches = [s for s in systems if s["id"] == target]
    else:
        matches = [s for s in systems if s["id"] == target or s["system"] == target]
    if len(matches) != 1:
        raise ValueError(f"Unknown or ambiguous system {selector!r}; choose an explicit inventory ID.")
    return matches[0]


def select_variant(system, *, emulator, core=None):
    """Validate an explicit backend override; do not infer launcher precedence."""
    if system["scope"] != "included":
        raise ValueError(f"{system['id']}: {system['scope_reason']}")
    matches = [
        v for v in system["variants"]
        if v["emulator"] == emulator and v["core"] == core
    ]
    if len(matches) != 1:
        raise ValueError("Unknown or ambiguous backend override; select an exact emulator/core variant.")
    if matches[0]["scope"] != "included":
        raise ValueError(matches[0]["scope_reason"])
    return matches[0]


def resolve_romm_platform(platforms, *, platform_id=None, slug=None):
    """Resolve an explicit selection against RomMClient.get_platforms() metadata.

    IDs are server-local. A caller must supply a server slug/ID chosen by the
    user or an explicitly reviewed alias; no frontend token is tried implicitly.
    """
    if (platform_id is None) == (slug is None):
        raise ValueError("Select exactly one server platform ID or slug.")
    if platform_id is not None and (type(platform_id) is not int or platform_id <= 0):
        raise ValueError("Platform ID must be a positive integer.")
    if slug is not None and (not isinstance(slug, str) or not slug.strip()):
        raise ValueError("Server platform slug must be non-empty.")
    if not isinstance(platforms, list):
        raise ValueError("Expected the /api/platforms metadata list.")
    seen = set()
    matches = []
    for platform in platforms:
        if not isinstance(platform, dict):
            raise ValueError("Invalid server platform metadata row.")
        pid = platform.get("id")
        if type(pid) is not int or pid <= 0 or pid in seen:
            raise ValueError("Missing, invalid or duplicate server platform ID.")
        seen.add(pid)
        tokens = [platform.get(key) for key in ("slug", "fs_slug")]
        if any(token is not None and not isinstance(token, str) for token in tokens):
            raise ValueError("Invalid server platform slug.")
        if (platform_id is not None and pid == platform_id) or (
            slug is not None and slug.strip().casefold() in {
                token.strip().casefold() for token in tokens if token
            }
        ):
            matches.append(platform)
    if len(matches) != 1:
        raise ValueError("Server platform selection is missing or ambiguous; refresh metadata or choose an ID.")
    return dict(matches[0])


def reconcile_manifests(pinned, candidate):
    """Report drift without promoting a candidate or inheriting capability evidence."""
    old = {s["id"]: s for s in pinned}
    new = {s["id"]: s for s in candidate}
    old_variants = {v["id"] for s in pinned for v in s["variants"]}
    new_variants = {v["id"] for s in candidate for v in s["variants"]}
    return {
        "added_systems": sorted(new.keys() - old.keys()),
        "removed_systems": sorted(old.keys() - new.keys()),
        "changed_systems": sorted(
            key for key in old.keys() & new.keys()
            if old[key]["manifest_fingerprint"] != new[key]["manifest_fingerprint"]
        ),
        "added_variants": sorted(new_variants - old_variants),
        "removed_variants": sorted(old_variants - new_variants),
        "ambiguous_duplicate_systems": sorted(
            name for name in {s["system"] for s in pinned + candidate}
            if (
                sum(s["system"] == name for s in pinned) > 1
                or sum(s["system"] == name for s in candidate) > 1
            ) and (
                [s["manifest_fingerprint"] for s in pinned if s["system"] == name]
                != [s["manifest_fingerprint"] for s in candidate if s["system"] == name]
            )
        ),
        "decision": "Keep 8.3.1 pinned; candidate changes require scope, issue and capability review before adoption.",
    }
