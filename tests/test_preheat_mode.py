"""Pre-heat start rules (preheat_mode) of the coordinator, checked on its own code."""
import ast
import unittest
from pathlib import Path
from types import SimpleNamespace

COORD = Path(__file__).resolve().parents[1] / "custom_components" / "smart_heating" / "coordinator.py"
TREE = ast.parse(COORD.read_text())
FUNCS = {}
for node in ast.walk(TREE):
    if isinstance(node, ast.FunctionDef) and node.name in ("_preheat_wanted", "_turn_off_delta"):
        code = compile(ast.Module(body=[node], type_ignores=[]), str(COORD), "exec")
        scope = {}
        exec(code, {"__builtins__": __builtins__}, scope)
        FUNCS[node.name] = scope[node.name]
MODES = next(
    ast.literal_eval(n.value) for n in TREE.body
    if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "PREHEAT_MODES"
)


def coord(mode, room, delta=0.3, hyst_off=0.4, heating=False):
    return SimpleNamespace(preheat_mode=mode, room_temperature=room, preheat_delta=delta,
                           hysteresis_off=hyst_off, _preheat_heating=heating)


def wanted(c, target=22.0):
    return FUNCS["_preheat_wanted"](c, target)


class PreheatModeTests(unittest.TestCase):
    def test_modes(self):
        self.assertEqual(MODES, ("below", "off_delta", "above"))

    def test_below_target_minus_value(self):
        self.assertTrue(wanted(coord("below", 21.7)))
        self.assertFalse(wanted(coord("below", 21.8)))

    def test_off_delta_target_plus_turn_off_delta(self):
        self.assertTrue(wanted(coord("off_delta", 22.3)))
        self.assertFalse(wanted(coord("off_delta", 22.4)))

    def test_above_target_plus_value(self):
        self.assertTrue(wanted(coord("above", 22.3)))
        self.assertFalse(wanted(coord("above", 22.4)))

    def test_unknown_mode_behaves_like_below(self):
        self.assertFalse(wanted(coord("x", 21.8)))

    def test_turn_off_point(self):
        off = FUNCS["_turn_off_delta"]
        self.assertEqual(off(coord("above", 0, delta=1.0, heating=True)), 1.0)
        self.assertEqual(off(coord("above", 0, delta=0.2, heating=True)), 0.4)
        self.assertEqual(off(coord("above", 0, delta=1.0, heating=False)), 0.4)
        self.assertEqual(off(coord("below", 0, delta=1.0, heating=True)), 0.4)


if __name__ == "__main__":
    unittest.main()
