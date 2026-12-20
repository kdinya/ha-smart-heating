"""Hysteresis turn-on/turn-off points of the coordinator are rounded to 0.01."""
import ast
import unittest
from pathlib import Path
from types import SimpleNamespace

COORD = Path(__file__).resolve().parents[1] / "custom_components" / "smart_heating" / "coordinator.py"
SOURCE = COORD.read_text()
TREE = ast.parse(SOURCE)
NAMES = ("_on_threshold", "_off_threshold", "_turn_off_delta")
SCOPE = {}
for node in ast.walk(TREE):
    if isinstance(node, ast.FunctionDef) and node.name in NAMES:
        code = compile(ast.Module(body=[node], type_ignores=[]), str(COORD), "exec")
        exec(code, {"__builtins__": __builtins__}, SCOPE)


def coord(on=0.1, off=0.2, mode="below", delta=0.1, preheat=False):
    c = SimpleNamespace(hysteresis_on=on, hysteresis_off=off, preheat_mode=mode,
                        preheat_delta=delta, _preheat_heating=preheat)
    c._turn_off_delta = lambda: SCOPE["_turn_off_delta"](c)
    return c


def on_point(c, target):
    return SCOPE["_on_threshold"](c, target)


def off_point(c, target):
    return SCOPE["_off_threshold"](c, target)


class ThresholdRoundingTests(unittest.TestCase):
    def test_all_targets_and_deltas_hit_the_exact_tenth(self):
        for i in range(150, 251):
            target = i / 10
            for d in (0.1, 0.2, 0.3, 0.4, 0.5):
                c = coord(on=d, off=d)
                low = round(target - d, 1)
                high = round(target + d, 1)
                # A room exactly on the threshold switches; 0.01 short of it does not.
                self.assertTrue(low <= on_point(c, target), (target, d))
                self.assertFalse(round(low + 0.01, 2) <= on_point(c, target), (target, d))
                self.assertTrue(high >= off_point(c, target), (target, d))
                self.assertFalse(round(high - 0.01, 2) >= off_point(c, target), (target, d))

    def test_user_example(self):
        c = coord(on=0.1, off=0.2)
        self.assertEqual(on_point(c, 22.0), 21.9)
        self.assertEqual(off_point(c, 22.0), 22.2)
        self.assertEqual(on_point(c, 22.2), 22.1)  # was 22.099999...

    def test_preheat_above_keeps_its_turn_off_point(self):
        c = coord(off=0.2, mode="above", delta=0.5, preheat=True)
        self.assertEqual(off_point(c, 22.0), 22.5)
        self.assertEqual(off_point(coord(off=0.2, mode="above", delta=0.5), 22.0), 22.2)

    def test_evaluate_uses_rounded_thresholds(self):
        self.assertNotIn("<= target - self.hysteresis_on", SOURCE)
        self.assertNotIn(">= target + self._turn_off_delta()", SOURCE)
        self.assertNotIn("< target + self._turn_off_delta()", SOURCE)
        self.assertNotIn("< target + self.hysteresis_off:", SOURCE)
        self.assertIn("round(target + self.hysteresis_off, 2)", SOURCE)


if __name__ == "__main__":
    unittest.main()
