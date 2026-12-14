"""Structural guards for stage 5 (power outage schedule / inverter)."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "smart_heating"
COORD = (COMPONENT / "coordinator.py").read_text()
INIT = (COMPONENT / "__init__.py").read_text()
SERVICES = (COMPONENT / "services.yaml").read_text()
CLIMATE = (COMPONENT / "climate.py").read_text()
CARD = (ROOT / "www" / "smart-heating-card.js").read_text()


class PowerContractTests(unittest.TestCase):
    def test_service_registered_and_documented(self):
        self.assertIn('"set_power_outage"', INIT)
        self.assertIn("set_power_outage:", SERVICES)
        for field in ("outage_entity", "outage_now_entity", "outage_pre_off_min", "outage_resume_min", "inverter_template"):
            self.assertIn(field + ":", SERVICES)
            self.assertIn(f'"{field}"', COORD)

    def test_template_tracked_by_result_not_polled(self):
        self.assertIn("async_track_template_result(", COORD)
        self.assertIn("async_track_point_in_utc_time(", COORD)
        self.assertNotIn("async_track_time_interval", COORD)

    def test_settings_persisted_and_unrecorded(self):
        self.assertIn('"power_allow_1": self._power_allow_1', COORD)
        for attr in ("inverter_template", "power_template_error", "power_outage_at"):
            self.assertIn(f'"{attr}",', CLIMATE)

    def test_card_pill_and_both_languages(self):
        self.assertIn("power-pill", CARD)
        self.assertIn("power_inverter: 'Інвертор'", CARD)
        self.assertIn("power_inverter: 'Inverter'", CARD)


if __name__ == "__main__":
    unittest.main()
