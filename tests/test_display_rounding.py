"""Stage 1 (OPTIMIZATION.md): display rounding must match the card exactly.

The helpers are loaded from coordinator.py without importing Home Assistant,
so these tests run in CI like the other repository tests.
"""
import ast
import math
import unittest
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "smart_heating"
HELPERS = ("_as_float", "round_like_js_round", "round_like_js_to_fixed")


def _load_helpers() -> dict:
    tree = ast.parse((COMPONENT / "coordinator.py").read_text(encoding="utf-8"))
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in HELPERS]
    namespace = {"math": math, "Decimal": Decimal, "ROUND_HALF_UP": ROUND_HALF_UP,
                 "InvalidOperation": InvalidOperation, "Any": Any}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "coordinator_helpers", "exec"), namespace)
    return namespace


H = _load_helpers()


class DisplayRoundingTests(unittest.TestCase):
    def test_humidity_rounds_to_whole_number_like_math_round(self):
        r = H["round_like_js_round"]
        self.assertEqual(r("40.04", 0), "40")
        self.assertEqual(r("40.5", 0), "41")
        self.assertEqual(r("39.49", 0), "39")

    def test_outdoor_rounds_to_tenths_like_card(self):
        r = H["round_like_js_round"]
        self.assertEqual(r("-0.83", 1), "-0.8")
        self.assertEqual(r("-0.85", 1), "-0.8")  # Math.round rounds .5 towards +inf
        self.assertEqual(r("21", 1), "21.0")
        self.assertEqual(r(5, 1), "5.0")

    def test_wind_matches_to_fixed(self):
        f = H["round_like_js_to_fixed"]
        self.assertEqual(f("1.75", 1), "1.8")
        self.assertEqual(f("0", 1), "0.0")
        self.assertEqual(f("1.15", 1), "1.1")  # binary 1.1499999... like JS toFixed

    def test_non_numeric_and_missing_values_pass_through(self):
        for fn in ("round_like_js_round", "round_like_js_to_fixed"):
            self.assertIsNone(H[fn](None, 1))
            self.assertEqual(H[fn]("rainy", 1), "rainy")
            self.assertEqual(H[fn]("nan", 1), "nan")


class StageOneContractTests(unittest.TestCase):
    def test_climate_keeps_config_attributes_out_of_recorder(self):
        source = (COMPONENT / "climate.py").read_text(encoding="utf-8")
        self.assertIn("_unrecorded_attributes = frozenset(", source)
        block = source.split("_unrecorded_attributes = frozenset(", 1)[1].split(")", 1)[0]
        self.assertIn('"programs"', block)
        for recorded in ("current_temperature", "heating", "effective_target_temperature"):
            self.assertNotIn(f'"{recorded}"', block, recorded)

    def test_number_and_switch_skip_unchanged_writes(self):
        for name in ("number.py", "switch.py"):
            source = (COMPONENT / name).read_text(encoding="utf-8")
            self.assertIn("async_add_listener(self._handle_data_update)", source, name)

    def test_removed_duplicate_attributes_stay_removed(self):
        source = (COMPONENT / "coordinator.py").read_text(encoding="utf-8")
        attrs = source.split("def attributes(self)", 1)[1]
        body = attrs.split('return {', 1)[1]
        for key in ('"room_temperature"', '"eco_timer_remaining"', '"switch_2_state"', '"contact_1_alert":'):
            self.assertNotIn(key, body, key)


if __name__ == "__main__":
    unittest.main()
