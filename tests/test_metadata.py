"""Metadata, translation, and backwards-compatibility tests for Pelican Panel."""

from __future__ import annotations

import ast
import json
from pathlib import Path
import struct
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
COMPONENT_DIR = REPO_ROOT / "custom_components" / "pelican_panel"


class TestIntegrationMetadata(unittest.TestCase):
    """Validate manifest, hacs.json, translations, and unique_id compatibility."""

    def test_manifest_json_valid_and_ordered(self) -> None:
        manifest = json.loads((COMPONENT_DIR / "manifest.json").read_text("utf-8"))
        keys = list(manifest.keys())
        self.assertEqual(keys[:2], ["domain", "name"])
        self.assertEqual(keys[2:], sorted(keys[2:]))
        self.assertEqual(manifest["domain"], "pelican_panel")
        self.assertTrue(manifest["config_flow"])
        self.assertEqual(manifest["integration_type"], "hub")
        self.assertTrue(manifest.get("categories"))

    def test_hacs_json_has_no_deprecated_keys(self) -> None:
        hacs = json.loads((REPO_ROOT / "hacs.json").read_text("utf-8"))
        self.assertNotIn("iot_class", hacs)
        self.assertNotIn("domains", hacs)
        self.assertTrue(hacs.get("zip_release"))
        self.assertEqual(hacs.get("filename"), "pelican_panel.zip")

    def test_translations_have_identical_key_structure(self) -> None:
        strings = json.loads((COMPONENT_DIR / "strings.json").read_text("utf-8"))
        en = json.loads((COMPONENT_DIR / "translations" / "en.json").read_text("utf-8"))
        de = json.loads((COMPONENT_DIR / "translations" / "de.json").read_text("utf-8"))

        def _collect_paths(obj: dict, prefix: str = "") -> set[str]:
            paths: set[str] = set()
            for key, value in obj.items():
                full = f"{prefix}.{key}" if prefix else key
                if isinstance(value, dict):
                    paths.update(_collect_paths(value, full))
                else:
                    paths.add(full)
            return paths

        self.assertEqual(_collect_paths(strings), _collect_paths(en))
        self.assertEqual(_collect_paths(strings), _collect_paths(de))

        for path in (
            COMPONENT_DIR / "strings.json",
            COMPONENT_DIR / "translations" / "en.json",
            COMPONENT_DIR / "translations" / "de.json",
        ):
            raw = path.read_text("utf-8")
            self.assertNotIn("http://", raw, f"Literal URL found in {path.name}")
            self.assertNotIn("https://", raw, f"Literal URL found in {path.name}")
            self.assertNotIn("'{", raw, f"Single-quoted placeholder found in {path.name}")

    def test_brand_image_dimensions_meet_hassfest_rules(self) -> None:
        brand_dir = COMPONENT_DIR / "brand"

        def _png_size(path: Path) -> tuple[int, int]:
            data = path.read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            return struct.unpack(">II", data[16:24])

        self.assertEqual(_png_size(brand_dir / "icon.png"), (256, 256))
        self.assertEqual(_png_size(brand_dir / "icon@2x.png"), (512, 512))
        logo_w, logo_h = _png_size(brand_dir / "logo.png")
        self.assertTrue(128 <= min(logo_w, logo_h) <= 256)
        logo2x_w, logo2x_h = _png_size(brand_dir / "logo@2x.png")
        self.assertTrue(256 <= min(logo2x_w, logo2x_h) <= 512)

    def test_all_python_files_parse_cleanly(self) -> None:
        for py_file in COMPONENT_DIR.glob("*.py"):
            source = py_file.read_text("utf-8")
            ast.parse(source, filename=str(py_file))

    def test_v1_unique_id_suffixes_preserved(self) -> None:
        """Ensure all 14 v1.x sensor unique_id suffixes and 3 button signals still exist."""
        sensor_src = (COMPONENT_DIR / "sensor.py").read_text("utf-8")
        expected_sensor_suffixes = [
            "status",
            "cpu_usage",
            "memory_usage",
            "disk_usage",
            "network_in",
            "network_out",
            "uptime",
            "memory_max",
            "disk_max",
            "backups",
            "databases",
            "allocations",
            "egg",
            "image",
        ]
        for suffix in expected_sensor_suffixes:
            self.assertIn(f'unique_id_suffix="{suffix}"', sensor_src)

        button_src = (COMPONENT_DIR / "button.py").read_text("utf-8")
        for signal_const in (
            "POWER_SIGNAL_START",
            "POWER_SIGNAL_STOP",
            "POWER_SIGNAL_RESTART",
        ):
            self.assertIn(signal_const, button_src)


if __name__ == "__main__":
    unittest.main()
