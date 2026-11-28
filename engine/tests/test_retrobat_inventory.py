"""Offline F0-04 fixture/contracts. Run directly or through tests/run.sh."""

import hashlib
import importlib.util
import json
from pathlib import Path, PureWindowsPath
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

from romm_sync_engine.retrobat_inventory import (  # noqa: E402
    PINNED_SHA256, parse_manifest, reconcile_manifests, resolve_romm_platform,
    select_system, select_variant,
)

SOURCE = ROOT / "docs/windows/sources/es_systems-8.3.1.cfg"


class InventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = SOURCE.read_bytes()
        cls.systems = parse_manifest(cls.raw, require_pin=True)

    def test_every_active_xml_variant_is_preserved(self):
        xml = ET.fromstring(self.raw)
        expected = [
            (s.findtext("name"), e.get("name"), (c.text or "").strip() if c is not None else None)
            for s in xml for e in s.findall("./emulators/emulator")
            for c in e.findall("./cores/core") or [None]
        ]
        actual = [
            (s["system"], v["emulator"], v["core"])
            for s in self.systems for v in s["variants"]
        ]
        self.assertEqual(actual, expected)
        self.assertEqual(len(self.systems), len(xml))
        self.assertEqual(len({v["id"] for s in self.systems for v in s["variants"]}), len(actual))
        self.assertNotIn("arcade", [s["system"] for s in self.systems])  # commented-out XML

    def test_wrong_pin_and_invalid_manifest_fail_explicitly(self):
        with self.assertRaises(ValueError):
            parse_manifest(self.raw + b"\n", require_pin=True)
        for raw in (b"<wrong/>", b"<systemList/>", b"<systemList><other/></systemList>",
                    b"<systemList><system/></systemList>"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_manifest(raw)

    def test_duplicate_systems_are_not_merged(self):
        with self.assertRaises(ValueError):
            select_system(self.systems, "starship")
        second = select_system(self.systems, "starship#2")
        self.assertEqual(second["system"], "starship")
        self.assertEqual(second["scope"], "excluded")
        first = select_system(self.systems, "first-starship", aliases={"first-starship": "starship"})
        self.assertEqual(first["id"], "starship")

    def test_explicit_alias_does_not_use_frontend_platform_tokens(self):
        self.assertEqual(select_system(self.systems, "my-ps1", aliases={"my-ps1": "psx"})["id"], "psx")
        with self.assertRaises(ValueError):
            select_system(self.systems, "my-ps1")
        with self.assertRaises(ValueError):
            select_system(self.systems, "arcade")
        self.assertEqual(
            select_system(self.systems, "singe")["frontend_platform_tokens"], ["alg", "daphne", "arcade"]
        )

    def test_standalone_subcores_and_explicit_override(self):
        system = select_system(self.systems, "laseractive")
        with self.assertRaises(ValueError):
            select_variant(system, emulator="ares")
        variant = select_variant(system, emulator="ares", core="MegaLD")
        self.assertEqual(variant["tracking_id"], "EMU-ares")
        with self.assertRaises(ValueError):
            select_variant(system, emulator="ares", core="made-up")
        n64 = select_system(self.systems, "n64")
        with self.assertRaises(ValueError):
            select_variant(n64, emulator="libretro")
        self.assertTrue(select_variant(n64, emulator="libretro", core="mupen64plus_next")["core_attributes"])

    def test_defaults_and_extension_constraints_survive(self):
        core = select_variant(select_system(self.systems, "gamecube"), emulator="libretro", core="dolphin")
        self.assertEqual(core["core_attributes"]["incompatible_extensions"], ".zip .7z")
        core = select_variant(select_system(self.systems, "daphne"), emulator="hypseus", core="hypseus")
        self.assertEqual(core["core_attributes"]["default"], "true")
        core = select_variant(select_system(self.systems, "neogeo"), emulator="raine")
        self.assertEqual(core["emulator_attributes"]["incompatible_extensions"], ".neo")

    def test_native_ports_fantasy_and_mixed_loaders_cannot_be_selected(self):
        for name in ("Windows", "steam", "pico8", "tic80", "wasm4", "lowresnx", "vircon32",
                     "starship#2", "singe", "exowin9x", "teknoparrot", "lindbergh"):
            with self.subTest(name=name):
                system = select_system(self.systems, name)
                self.assertNotEqual(system["scope"], "included")
                self.assertTrue(system["scope_reason"])
                with self.assertRaises(ValueError):
                    select_variant(system, emulator="anything")
        with self.assertRaises(ValueError):
            select_variant(select_system(self.systems, "daphne"), emulator="singe2", core="singe2")

    def test_coreless_libretro_is_review_needed_not_included(self):
        variant = next(v for v in select_system(self.systems, "triforce")["variants"]
                       if v["emulator"] == "libretro")
        self.assertEqual(variant["scope"], "review-needed")
        self.assertIsNone(variant["tracking_id"])
        self.assertTrue(variant["scope_reason"])

    def test_no_unknown_capability_is_promoted(self):
        for system in self.systems:
            self.assertIsNone(system["romm_platform_id"])
            for variant in system["variants"]:
                self.assertEqual(variant["native_save"], "unknown")
                self.assertEqual(variant["native_savestate"], "unknown")
                self.assertEqual(variant["capability_sources"], [])
                self.assertIsNone(variant["runtime_version"])
                self.assertEqual(variant["live_evidence"], [])

    def test_windows_paths_and_commands_are_read_only(self):
        system = select_system(self.systems, "psx")
        self.assertEqual(PureWindowsPath(system["path"]).parts, ("~", "..", "roms", "psx"))
        self.assertIn("%HOME%\\emulatorLauncher.exe", system["command"])
        self.assertIn("%EMULATOR%", system["command"])
        self.assertIn("%CORE%", system["command"])
        self.assertEqual(hashlib.sha256(SOURCE.read_bytes()).hexdigest(), PINNED_SHA256)

    def test_reconciliation_detects_attributes_variants_and_system_changes(self):
        before = parse_manifest(b"""<systemList><system><name>test</name><hardware>console</hardware>
            <emulators><emulator name="libretro"><cores><core>x</core></cores></emulator></emulators>
            </system><system><name>removed</name></system></systemList>""")
        after = parse_manifest(b"""<systemList><system><name>test</name><hardware>console</hardware>
            <emulators><emulator name="libretro"><cores><core default="true">x</core><core>y</core>
            </cores></emulator></emulators></system><system><name>added</name></system></systemList>""")
        result = reconcile_manifests(before, after)
        self.assertEqual(result["changed_systems"], ["test"])
        self.assertEqual(result["added_systems"], ["added"])
        self.assertEqual(result["removed_systems"], ["removed"])
        self.assertEqual(result["added_variants"], ["test/libretro/y"])
        self.assertEqual(reconcile_manifests(before, before)["changed_systems"], [])

    def test_generated_coverage_and_issue_receipts(self):
        spec = importlib.util.spec_from_file_location(
            "matrix_generator", ROOT / "scripts/windows/generate-support-matrix.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for name, value in module.generate().items():
            self.assertEqual(json.loads((ROOT / "docs/windows" / name).read_text(encoding="utf-8")), value)
        matrix = module.generate()["support-matrix.json"]
        for system in matrix["systems"]:
            for variant in system["variants"]:
                if variant["scope"] == "included":
                    self.assertTrue(variant["issue"].startswith("https://github.com/bayramog/ludo/issues/"))
                    self.assertTrue(variant["tracking_id"].startswith(("EMU-", "CORE-")))
                else:
                    self.assertTrue(variant["scope_reason"])
        ares = matrix["adapters"]["EMU-ares"]
        self.assertIn("laseractive/ares/MegaLD", ares)
        self.assertIn("laseractive/ares/NecLD", ares)
        self.assertIn("n64/ares/Nintendo64", ares)


class RomMMetadataTests(unittest.TestCase):
    def setUp(self):
        # Synthetic /api/platforms shape, not live RomM mapping evidence.
        self.platforms = [
            {"id": 731, "slug": "ps", "fs_slug": "custom-ps1", "name": "PlayStation"},
            {"id": 902, "slug": "ngc", "fs_slug": "gamecube", "name": "GameCube"},
        ]

    def test_explicit_server_selection_returns_server_local_id(self):
        self.assertEqual(resolve_romm_platform(self.platforms, slug="PS")["id"], 731)
        self.assertEqual(resolve_romm_platform(self.platforms, slug="custom-ps1")["id"], 731)
        self.assertEqual(resolve_romm_platform(self.platforms, platform_id=902)["slug"], "ngc")
        other_server = [{**self.platforms[0], "id": 42}]
        self.assertEqual(resolve_romm_platform(other_server, slug="ps")["id"], 42)

    def test_frontend_slug_and_names_are_not_assumed_to_be_server_ids(self):
        for kwargs in ({}, {"slug": "psx"}, {"slug": "PlayStation"}, {"platform_id": 1},
                       {"slug": "ps", "platform_id": 731}, {"platform_id": "731"},
                       {"platform_id": True}, {"slug": ""}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                resolve_romm_platform(self.platforms, **kwargs)

    def test_ambiguous_and_malformed_metadata_fail(self):
        ambiguous = self.platforms + [{"id": 33, "slug": "ps", "fs_slug": "other"}]
        with self.assertRaises(ValueError):
            resolve_romm_platform(ambiguous, slug="ps")
        self.assertEqual(resolve_romm_platform(ambiguous, platform_id=33)["id"], 33)
        for rows in ([], {}, [None], [{"slug": "ps"}], [{"id": True}], [{"id": 1, "slug": 5}],
                     self.platforms + [self.platforms[0]]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                resolve_romm_platform(rows, slug="ps")


if __name__ == "__main__":
    unittest.main()
