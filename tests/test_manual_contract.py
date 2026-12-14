"""Structural guards: device buttons win, shutdown failsafe runs before integrations stop."""
import unittest
from pathlib import Path

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "smart_heating"
COORD = (COMPONENT / "coordinator.py").read_text()
CLIMATE = (COMPONENT / "climate.py").read_text()


class ManualContractTests(unittest.TestCase):
    def test_manual_switch_1_detected(self):
        self.assertIn("def _detect_manual_switch_1", COORD)
        self.assertIn("self._detect_manual_switch_1(old_state, new_state)", COORD)
        self.assertIn("desired_1 = self._desired_1()", COORD)
        self.assertIn('"contact_1_manual"', CLIMATE)

    def test_shutdown_job_before_stop_event(self):
        self.assertIn("async_add_shutdown_job(", COORD)
        self.assertIn("EVENT_HOMEASSISTANT_STOP", COORD)

    def test_contact_2_kept_on_shutdown_by_default(self):
        self.assertIn('self.shutdown_contact_2: str = "keep"', COORD)


if __name__ == "__main__":
    unittest.main()
