"""1.1.0: card preferences are kept in Home Assistant, not only in the browser."""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "smart_heating"
COORD = (COMPONENT / "coordinator.py").read_text()
TREE = ast.parse(COORD)
SCOPE = {"re": re, "Any": object}
for node in TREE.body:
    if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("_CARD_KEY", "_CARD_TIME"):
        exec(compile(ast.Module(body=[node], type_ignores=[]), "coordinator.py", "exec"), SCOPE)
    if isinstance(node, ast.FunctionDef) and node.name == "sanitize_card_settings":
        exec(compile(ast.Module(body=[node], type_ignores=[]), "coordinator.py", "exec"), SCOPE)
sanitize = SCOPE["sanitize_card_settings"]


class SanitizeTests(unittest.TestCase):
    def test_keeps_known_values(self):
        raw = {
            "theme": "dark", "language": "en",
            "theme_schedule": {"enabled": True, "light": "07:00", "dark": "20:30"},
            "labels": {"title": "Дім"}, "labels_visible": {"wind": False},
        }
        self.assertEqual(sanitize(raw), raw)

    def test_drops_garbage(self):
        out = sanitize({"theme": "pink", "language": "<script>", "labels": {"bad key": "x", "ok": 5},
                        "labels_visible": {"a": "yes"}, "theme_schedule": {"light": "7am"}, "other": 1})
        self.assertEqual(out, {"labels": {}, "labels_visible": {}, "theme_schedule": {"enabled": False}})

    def test_not_a_dict(self):
        self.assertEqual(sanitize(None), {})
        self.assertEqual(sanitize([1]), {})

    def test_long_label_is_cut(self):
        self.assertEqual(len(sanitize({"labels": {"title": "x" * 500}})["labels"]["title"]), 120)


class ContractTests(unittest.TestCase):
    def test_persisted_and_restored(self):
        self.assertIn('"card_settings": self.card_settings', COORD)
        self.assertIn('sanitize_card_settings(stored.get("card_settings"))', COORD)

    def test_attribute_not_recorded(self):
        self.assertIn('"card_settings"', (COMPONENT / "climate.py").read_text())

    def test_service_registered_and_documented(self):
        self.assertIn('"set_card_settings"', (COMPONENT / "__init__.py").read_text())
        self.assertIn("set_card_settings:", (COMPONENT / "services.yaml").read_text())

    def test_backup_survives_remove_and_re_add(self):
        init = (COMPONENT / "__init__.py").read_text()
        self.assertIn("_async_backup_removed_entry(hass, entry)", init)
        self.assertIn("await self._async_load_backup()", COORD)


if __name__ == "__main__":
    unittest.main()
