"""Structural guards for the stage-2 logic fixes (see OPTIMIZATION.md)."""
import re
import unittest
from pathlib import Path

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "smart_heating"
COORD = (COMPONENT / "coordinator.py").read_text()
CLIMATE = (COMPONENT / "climate.py").read_text()
SWITCH = (COMPONENT / "switch.py").read_text()


class Stage2ContractTests(unittest.TestCase):
    def test_relays_wait_for_restore(self):
        """2.0: after a restart no relay is switched before heat/off is restored."""
        body = COORD[COORD.index("def sync_output"):]
        self.assertRegex(body[:600], r"if self\._shutdown_executed or not self\._restored:")
        self.assertIn("self._restored: bool = False", COORD)
        self.assertIn("self.data.mark_restored()", CLIMATE)

    def test_hour_and_eco_timers(self):
        """2.1/2.2: schedule and Eco end are timed, not waiting for a sensor event."""
        self.assertIn("async_track_time_change(", COORD)
        self.assertIn("async_track_point_in_utc_time(", COORD)

    def test_relay_timeout_is_scheduled(self):
        """2.3: relay feedback is re-checked after relay_timeout."""
        self.assertEqual(COORD.count("self._schedule_relay_check("), 2)
        self.assertIn("async_call_later(", COORD)

    def test_weather_attribute_updates_not_dropped(self):
        """2.4: no blanket early return on equal state before weather handling."""
        body = COORD[COORD.index("def _state_changed"):COORD.index("def _state_changed") + 3000]
        self.assertNotIn("old_state.state == new_state.state:\n            return", body)

    def test_service_domain_follows_entity(self):
        """2.5: input_boolean/light outputs get their own domain's services."""
        self.assertNotRegex(COORD, r'async_call\(\s*"switch"')
        self.assertNotRegex(SWITCH, r'async_call\(\s*"switch"')

    def test_settings_persisted(self):
        """2.6: card settings are part of the Store snapshot."""
        body = COORD[COORD.index("def _store_data"):COORD.index("def _async_save_store")]
        for key in ("hysteresis_on", "hysteresis_off", "eco_temperature", "relay_timeout", "temp_step"):
            self.assertIn(f'"{key}"', body)

    def test_native_climate_api_with_fallback(self):
        """2.8: HA 2026.12+ native_* properties, legacy names on older HA."""
        self.assertIn('hasattr(ClimateEntity, "native_current_temperature")', CLIMATE)
        self.assertIn("def native_current_temperature", CLIMATE)
        self.assertIn("def native_target_temperature", CLIMATE)
        self.assertIn("_attr_native_temperature_unit", CLIMATE)

    def test_timers_cancelled_on_stop(self):
        """2.13: timers are cleaned up on unload and HA stop."""
        self.assertGreaterEqual(COORD.count("self._cancel_timers()"), 2)


if __name__ == "__main__":
    unittest.main()
