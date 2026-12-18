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
        for field in ("outage_entity", "power_back_entity", "outage_pre_off_min", "outage_resume_min", "inverter_template"):
            self.assertIn(field + ":", SERVICES)
            self.assertIn(f'"{field}"', COORD)

    def test_template_tracked_by_result_not_polled(self):
        self.assertIn("async_track_template_result(", COORD)
        self.assertIn("async_track_point_in_utc_time(", COORD)
        self.assertNotIn("async_track_time_interval", COORD)

    def test_settings_persisted_and_unrecorded(self):
        self.assertIn('"power_allow_1": self._power_allow_1', COORD)
        for attr in ("inverter_template", "power_template_error", "power_outage_at", "power_next_outage", "power_back_at"):
            self.assertIn(f'"{attr}",', CLIMATE)

    def test_no_grid_monitor_entity(self):
        for text in (COORD, INIT, SERVICES, CLIMATE, CARD):
            self.assertNotIn("outage_now", text)

    def test_card_icon_times_and_both_languages(self):
        self.assertIn("power-icon", CARD)
        self.assertIn("power-times", CARD)
        self.assertNotIn("power-pill", CARD)
        for key in ("power_grid", "power_inverter", "power_off_at", "power_on_at", "power_tomorrow"):
            self.assertEqual(CARD.count(key + ": '"), 2, key)


if __name__ == "__main__":
    unittest.main()

    def test_stale_sources_exposed_to_template(self):
        self.assertIn('{"stale": sorted(self._power_suspect)}', COORD)
        self.assertIn("TrackTemplate(template, self._power_variables())", COORD)
        self.assertIn("self._power_last", COORD)

    def test_fresh_wait_has_limit_and_last_values_survive_restart(self):
        self.assertIn("FRESH_DATA_MAX_WAIT_MIN", COORD)
        self.assertIn("_power_last_store", COORD)
        self.assertIn("await self._async_load_power_last()", COORD)
