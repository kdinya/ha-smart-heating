"""Runtime state and hysteresis controller for Smart Heating."""
from __future__ import annotations

import logging
import math
import re
import time
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from datetime import datetime, timedelta
from typing import Any, Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HassJob, HomeAssistant, callback
from homeassistant.exceptions import TemplateError
from homeassistant.helpers.event import (
    async_call_later,
    async_track_point_in_utc_time,
    async_track_state_change_event,
    async_track_template_result,
    async_track_time_change,
    TrackTemplate,
)
from homeassistant.helpers.template import Template
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    ATTR_HEATING,
    FRESH_DATA_MAX_WAIT_MIN,
    CONF_HUMIDITY,
    CONF_HYSTERESIS,
    CONF_HYSTERESIS_ON,
    CONF_HYSTERESIS_OFF,
    CONF_NAME,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_PRECIPITATION,
    CONF_ROOM_TEMPERATURE,
    CONF_SWITCH_1,
    CONF_SWITCH_2,
    CONF_TARGET_TEMPERATURE,
    CONF_MIN_TARGET_TEMPERATURE,
    CONF_MAX_TARGET_TEMPERATURE,
    DEFAULT_MIN_TARGET_TEMPERATURE,
    DEFAULT_MAX_TARGET_TEMPERATURE,
    CONF_ECO_TEMPERATURE,
    CONF_RELAY_TIMEOUT,
    CONF_TEMP_STEP,
    DEFAULT_ECO_TEMPERATURE,
    DEFAULT_RELAY_TIMEOUT,
    DEFAULT_TEMP_STEP,
    MIN_ECO_TEMPERATURE,
    MAX_ECO_TEMPERATURE,
    MIN_RELAY_TIMEOUT,
    MAX_RELAY_TIMEOUT,
    MIN_TEMP_STEP,
    MAX_TEMP_STEP,
    CONF_WEATHER,
    CONF_WIND,
    DEFAULT_HYSTERESIS_ON,
    DEFAULT_HYSTERESIS_OFF,
    DEFAULT_NAME,
    DEFAULT_TARGET,
    ENTITY_KEYS,
    MAX_TARGET,
    MIN_HYSTERESIS_ON,
    MAX_HYSTERESIS_ON,
    MIN_HYSTERESIS_OFF,
    MAX_HYSTERESIS_OFF,
    MIN_TARGET,
    STORE_SAVE_DELAY,
)

_LOGGER = logging.getLogger(__name__)
UNAVAILABLE_STATES = {"unknown", "unavailable", "none", ""}
# A relay report within this many seconds after our own command is treated as
# the echo of that command (Zigbee relays may report a stale state once).
OWN_COMMAND_ECHO_WINDOW = 3.0
# Stage 5: power outage schedule / inverter.
POWER_NORMAL = "normal"
POWER_PRE_OUTAGE = "pre_outage"
POWER_OUTAGE = "outage"
POWER_INVERTER = "inverter"
# Pre-heat window before the scheduled turn-off (not a pause).
POWER_PREHEAT = "preheat"
POWER_HOLD_MODES = (POWER_PRE_OUTAGE, POWER_OUTAGE, POWER_INVERTER)
DEFAULT_OUTAGE_PRE_OFF_MIN = 10
DEFAULT_OUTAGE_RESUME_MIN = 15
MAX_OUTAGE_MINUTES = 240
DEFAULT_PREHEAT_LEAD_MIN = 20
DEFAULT_PREHEAT_DELTA = 0.1
# When the pre-heat check turns the boiler on (room temperature vs target):
# "below"     - room <= target - preheat_delta (the original rule, default);
# "off_delta" - room < target + hysteresis_off (anything short of the turn-off point);
# "above"     - room <= target + preheat_delta; heats up to that point at least.
PREHEAT_MODES = ("below", "off_delta", "above")
DEFAULT_PREHEAT_MODE = "below"
MIN_PREHEAT_DELTA = 0.1
MAX_PREHEAT_DELTA = 5.0
_TRUE_RESULTS = {"true", "on", "1", "yes"}
_FALSE_RESULTS = {"false", "off", "0", "no"}


def parse_template_bool(result: Any) -> bool | None:
    """Template result as bool; None for errors, unknown or unavailable."""
    if isinstance(result, Exception):
        return None
    if isinstance(result, bool):
        return result
    text = str(result).strip().lower() if result is not None else ""
    if text in _TRUE_RESULTS:
        return True
    if text in _FALSE_RESULTS:
        return False
    return None


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def clamp(value: float, low: float, high: float) -> float:
    """Keep a value inside its supported range."""
    return min(high, max(low, value))


def _as_float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def round_like_js_round(value: Any, digits: int) -> str | None:
    """Round the way the card's ``Math.round(x * 10**d) / 10**d`` does.

    Display values are rounded before they reach the climate attributes, so a
    sensor drifting by 0.01 no longer produces a new state (and a new recorder
    row) while the card would have shown exactly the same number anyway.
    Non-numeric values are passed through unchanged.
    """
    if value is None:
        return None
    number = _as_float(value)
    if number is None:
        return value
    factor = 10 ** digits
    rounded = math.floor(number * factor + 0.5) / factor
    if digits == 0:
        return str(int(rounded))
    return repr(rounded)


def round_like_js_to_fixed(value: Any, digits: int) -> str | None:
    """Round the way the card's ``Number(x).toFixed(d)`` does (exact binary value, ties up)."""
    if value is None:
        return None
    number = _as_float(value)
    if number is None:
        return value
    try:
        quantum = Decimal(1).scaleb(-digits)
        return str(Decimal(number).quantize(quantum, rounding=ROUND_HALF_UP))
    except InvalidOperation:
        return value



def _service_domain(entity_id: str) -> str:
    """Domain whose turn_on/turn_off services drive the entity (switch, input_boolean, light...)."""
    return entity_id.split(".", 1)[0] if "." in entity_id else "homeassistant"


_CARD_KEY = re.compile(r"^[a-z0-9_]{1,32}$")
_CARD_TIME = re.compile(r"^\d{2}:\d{2}$")


def sanitize_card_settings(raw: Any) -> dict[str, Any]:
    """Keep only well-formed card preferences (small, JSON-safe, known shapes)."""
    if not isinstance(raw, dict):
        return {}
    out: dict[str, Any] = {}
    theme = raw.get("theme")
    if theme in ("light", "dark"):
        out["theme"] = theme
    language = raw.get("language")
    if isinstance(language, str) and _CARD_KEY.match(language) and len(language) <= 8:
        out["language"] = language
    sched = raw.get("theme_schedule")
    if isinstance(sched, dict):
        clean: dict[str, Any] = {"enabled": sched.get("enabled") is True}
        for key in ("light", "dark"):
            if isinstance(sched.get(key), str) and _CARD_TIME.match(sched[key]):
                clean[key] = sched[key]
        out["theme_schedule"] = clean
    labels = raw.get("labels")
    if isinstance(labels, dict):
        out["labels"] = {
            k: v[:120] for k, v in list(labels.items())[:40]
            if isinstance(k, str) and _CARD_KEY.match(k) and isinstance(v, str)
        }
    visible = raw.get("labels_visible")
    if isinstance(visible, dict):
        out["labels_visible"] = {
            k: v for k, v in list(visible.items())[:40]
            if isinstance(k, str) and _CARD_KEY.match(k) and isinstance(v, bool)
        }
    return out

class SmartHeatingData:
    """State container shared by all entities of one heating device."""

    def get_config_or_option(self, key: str, default: Any = None) -> Any:
        """Read a setting or entity ID, giving precedence to options over data."""
        if key in self.entry.options:
            val = self.entry.options[key]
            return val if val is not None and val != "" else None
        val = self.entry.data.get(key)
        return val if val is not None and val != "" else default

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.name = entry.data.get(CONF_NAME, DEFAULT_NAME)
        self.min_target_temperature = clamp(
            float(self.get_config_or_option(CONF_MIN_TARGET_TEMPERATURE, DEFAULT_MIN_TARGET_TEMPERATURE)),
            MIN_TARGET,
            MAX_TARGET,
        )
        self.max_target_temperature = clamp(
            float(self.get_config_or_option(CONF_MAX_TARGET_TEMPERATURE, DEFAULT_MAX_TARGET_TEMPERATURE)),
            MIN_TARGET,
            MAX_TARGET,
        )
        if self.min_target_temperature > self.max_target_temperature:
            self.min_target_temperature, self.max_target_temperature = (
                self.max_target_temperature,
                self.min_target_temperature,
            )
        self.target_temperature = clamp(
            float(self.get_config_or_option(CONF_TARGET_TEMPERATURE, DEFAULT_TARGET)),
            self.min_target_temperature,
            self.max_target_temperature,
        )
        self.hysteresis_on = clamp(
            float(self.get_config_or_option(CONF_HYSTERESIS_ON, self.get_config_or_option(CONF_HYSTERESIS, DEFAULT_HYSTERESIS_ON))),
            MIN_HYSTERESIS_ON,
            MAX_HYSTERESIS_ON,
        )
        self.hysteresis_off = clamp(
            float(self.get_config_or_option(CONF_HYSTERESIS_OFF, DEFAULT_HYSTERESIS_OFF)),
            MIN_HYSTERESIS_OFF,
            MAX_HYSTERESIS_OFF,
        )
        self.enabled = True
        self.heating = False
        self.contact_1_enabled = True
        self.contact_2_enabled = False
        self.eco_temperature = clamp(
            float(self.get_config_or_option(CONF_ECO_TEMPERATURE, DEFAULT_ECO_TEMPERATURE)),
            MIN_ECO_TEMPERATURE,
            MAX_ECO_TEMPERATURE,
        )
        self.relay_timeout = clamp(
            float(self.get_config_or_option(CONF_RELAY_TIMEOUT, DEFAULT_RELAY_TIMEOUT)),
            MIN_RELAY_TIMEOUT,
            MAX_RELAY_TIMEOUT,
        )
        self.temp_step = clamp(
            float(self.get_config_or_option(CONF_TEMP_STEP, DEFAULT_TEMP_STEP)),
            MIN_TEMP_STEP,
            MAX_TEMP_STEP,
        )
        self._store: Store | None = Store(hass, 1, f"smart_heating_{entry.entry_id}") if hass else None
        # Last values of the inverter template's sources, kept across restarts:
        # a source showing another value after a restart has a new reading.
        self._power_last_store: Store | None = (
            Store(hass, 1, f"smart_heating_{entry.entry_id}_power_last") if hass else None
        )
        self.active_program: str | None = None
        self.programs: dict[str, Any] = {
            "P1": {
                "name": "P1",
                "hours": [0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 0],
            }
        }
        self.eco_timer_until: float | None = None
        # 1.1.0: card preferences (theme, theme schedule, language, labels) kept in HA,
        # so they survive a browser cache clean and are the same on every device.
        self.card_settings: dict[str, Any] = {}
        self._switch_1_requested_state: str | None = None
        self._switch_1_requested_time: float = 0.0
        self._switch_2_requested_state: str | None = None
        self._switch_2_requested_time: float = 0.0
        self.climate_entity_id: str | None = None
        self.entity_ids: set[str] = set()

        self._switch_1_last_sent_time: float = 0.0
        self._switch_2_last_sent_time: float = 0.0
        # Recent commands sent to contact 2 (state -> time): their late echo is
        # not a hand-made switch.
        self._switch_2_cmd_times: dict[str, float] = {}
        self.relay_mismatch_1: bool = False
        self.relay_mismatch_2: bool = False
        self.relay_warning: str | None = None
        self.room_temperature: float | None = None
        self.shutdown_contact_1: str = "turn_off"
        # Contact 2 is the external programmer line: kept as is on HA shutdown by default.
        self.shutdown_contact_2: str = "keep"
        self._shutdown_executed: bool = False
        self._remove_listener: Callable[[], None] | None = None
        self._listeners: list[Callable[[], None]] = []
        self.relay_warning_2: str | None = None
        self._display_cache: tuple[Any, ...] | None = None
        # Stage 2.0: no relay is switched until the climate entity restored
        # the previous mode (heat/off) after a restart.
        self._restored: bool = False
        self._published: Any = None
        self._remove_hour_listener: Callable[[], None] | None = None
        self._remove_eco_timer: Callable[[], None] | None = None
        self._relay_check_1: Callable[[], None] | None = None
        self._relay_check_2: Callable[[], None] | None = None
        self._switch_1_cmd_time: float = 0.0
        self._remove_shutdown_job: Callable[[], None] | None = None
        # Stage 5: power outage schedule and inverter (all optional).
        self.outage_entity: str | None = None
        self.power_back_entity: str | None = None
        self.outage_pre_off_min: int = DEFAULT_OUTAGE_PRE_OFF_MIN
        self.outage_resume_min: int = DEFAULT_OUTAGE_RESUME_MIN
        self.inverter_template: str | None = None
        # Turning the boiler off/on by the outage schedule can be switched off.
        self.outage_control_enabled: bool = True
        # Pre-heat: at (outage - preheat_lead_min) turn the boiler on if the room
        # is below the threshold chosen by preheat_mode (see PREHEAT_MODES); it runs
        # until the turn-off point or the scheduled turn-off. Only with outage_control_enabled.
        self.preheat_enabled: bool = False
        self.preheat_lead_min: int = DEFAULT_PREHEAT_LEAD_MIN
        self.preheat_delta: float = DEFAULT_PREHEAT_DELTA
        self.preheat_mode: str = DEFAULT_PREHEAT_MODE
        self._preheat_pending: bool = False
        # Heating started by the pre-heat (ends with the window, not later).
        self._preheat_heating: bool = False
        self.power_mode: str = POWER_NORMAL
        self.power_template_error: str | None = None
        self._inverter_on: bool = False
        # Fresh-data gate for the inverter template: after a start, a template
        # change or a source entity coming back, its value may be a stale cached
        # one (MQTT retained / restored state). Until a source shows a new value
        # (every source for a template without the `stale` variable), "grid" is
        # not trusted and the pause stays on.
        self.power_wait_data: bool = False
        self._power_suspect: dict[str, str] = {}
        self._power_fresh: set[str] = set()
        # Last valid value of each source: a source that comes back with a
        # different value shows a new reading, not a cached one.
        self._power_last: dict[str, str] = {}
        self._power_sources: set[str] = set()
        self._remove_power_sources: Callable[[], None] | None = None
        self._remove_fresh_timer: Callable[[], None] | None = None
        # Room sensor value confirmed since the start: after an HA restart a
        # battery Zigbee sensor shows its cached (possibly hours old) value
        # until it reports again, so the card marks that value as unconfirmed.
        self.room_temperature_fresh = False
        self._remove_room_timer: Callable[[], None] | None = None
        self._planned_outage: datetime | None = None
        # Contacts switched on by hand (card or device) while paused by stage 5.
        self._power_allow_1: bool = False
        self._power_allow_2: bool = False
        self._remove_power_listener: Callable[[], None] | None = None
        self._remove_power_template: Callable[[], None] | None = None
        self._remove_power_timer: Callable[[], None] | None = None

    # -- listener plumbing -------------------------------------------------

    def async_add_listener(self, update_callback: Callable[[], None]) -> Callable[[], None]:
        """Register a callback invoked after every evaluation. Returns an unsubscribe function."""
        self._listeners.append(update_callback)

        def _remove() -> None:
            if update_callback in self._listeners:
                self._listeners.remove(update_callback)

        return _remove

    def _notify_listeners(self) -> None:
        self._published = self._published_snapshot()
        for update_callback in list(self._listeners):
            update_callback()

    def _published_snapshot(self) -> Any:
        """Everything the entities expose; used to skip no-op notifications."""
        room = self.room_temperature
        return (
            self.enabled,
            self.heating,
            round(room, 1) if room is not None else None,
            self.attributes,
        )

    def _notify_if_changed(self) -> None:
        """Notify the entities only when something they expose changed."""
        if self._published_snapshot() != self._published:
            self._notify_listeners()

    @callback
    def mark_restored(self) -> None:
        """Called once the climate entity restored its previous state."""
        if self._restored:
            return
        self._restored = True
        self.evaluate()

    # -- lifecycle ---------------------------------------------------------

    async def async_start(self) -> None:
        """Begin watching the configured source entities."""
        if self._store:
            try:
                stored = await self._store.async_load()
                if not stored:
                    stored = await self._async_load_backup()
                if stored and isinstance(stored, dict):
                    self.card_settings = sanitize_card_settings(stored.get("card_settings"))
                    if "active_program" in stored:
                        self.active_program = stored.get("active_program")
                    if "programs" in stored and isinstance(stored.get("programs"), dict):
                        for pid, pdata in stored["programs"].items():
                            valid_p = self._validate_program_dict(str(pid), pdata)
                            if valid_p is not None:
                                self.programs[str(pid)] = valid_p
                    for key, low, high in (
                        ("hysteresis_on", MIN_HYSTERESIS_ON, MAX_HYSTERESIS_ON),
                        ("hysteresis_off", MIN_HYSTERESIS_OFF, MAX_HYSTERESIS_OFF),
                        ("eco_temperature", MIN_ECO_TEMPERATURE, MAX_ECO_TEMPERATURE),
                        ("relay_timeout", MIN_RELAY_TIMEOUT, MAX_RELAY_TIMEOUT),
                        ("temp_step", MIN_TEMP_STEP, MAX_TEMP_STEP),
                    ):
                        if key in stored:
                            try:
                                setattr(self, key, clamp(float(stored[key]), low, high))
                            except (TypeError, ValueError):
                                pass
                    if "contact_1_enabled" in stored:
                        self.contact_1_enabled = bool(stored.get("contact_1_enabled"))
                    if "contact_2_enabled" in stored:
                        self.contact_2_enabled = bool(stored.get("contact_2_enabled"))
                    if "min_target_temperature" in stored:
                        try:
                            self.min_target_temperature = clamp(
                                float(stored["min_target_temperature"]), MIN_TARGET, MAX_TARGET
                            )
                        except (TypeError, ValueError):
                            pass
                    if "shutdown_contact_1" in stored:
                        self.shutdown_contact_1 = str(stored.get("shutdown_contact_1", "turn_off"))
                    if "shutdown_contact_2" in stored:
                        self.shutdown_contact_2 = str(stored.get("shutdown_contact_2", "keep"))
                    self._load_power_store(stored)
                    if "max_target_temperature" in stored:
                        try:
                            self.max_target_temperature = clamp(
                                float(stored["max_target_temperature"]), MIN_TARGET, MAX_TARGET
                            )
                        except (TypeError, ValueError):
                            pass
                    if self.min_target_temperature > self.max_target_temperature:
                        self.min_target_temperature, self.max_target_temperature = (
                            self.max_target_temperature,
                            self.min_target_temperature,
                        )
                    if "target_temperature" in stored:
                        try:
                            self.target_temperature = clamp(
                                float(stored["target_temperature"]),
                                self.min_target_temperature,
                                self.max_target_temperature,
                            )
                        except (TypeError, ValueError):
                            pass
                    else:
                        self.target_temperature = clamp(
                            self.target_temperature,
                            self.min_target_temperature,
                            self.max_target_temperature,
                        )
            except Exception as err:
                _LOGGER.warning("Could not load stored programs: %s", err)
        if "P1" not in self.programs:
            self.programs["P1"] = {
                "name": "P1",
                "hours": [0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 0],
            }
        entity_ids = [
            entity_id
            for key in ENTITY_KEYS
            if (entity_id := self.get_config_or_option(key))
        ]
        async def _async_on_ha_stop(_event: Any) -> None:
            await self._async_execute_shutdown_failsafe()

        self._remove_stop_listener = self.hass.bus.async_listen_once(
            EVENT_HOMEASSISTANT_STOP,
            _async_on_ha_stop,
        )
        # Shutdown jobs run before EVENT_HOMEASSISTANT_STOP, i.e. while MQTT,
        # Zigbee and other integrations are still connected. With only the STOP
        # listener the turn_off command could be lost (seen with Zigbee2MQTT).
        if hasattr(self.hass, "async_add_shutdown_job"):
            self._remove_shutdown_job = self.hass.async_add_shutdown_job(
                HassJob(self._async_execute_shutdown_failsafe, "smart_heating shutdown failsafe")
            )
        if entity_ids:
            self._remove_listener = async_track_state_change_event(
                self.hass, entity_ids, self._state_changed
            )
        # Stage 2.1: the schedule switches target exactly at the top of the hour.
        self._remove_hour_listener = async_track_time_change(
            self.hass, self._on_hour_change, minute=0, second=0
        )
        await self._async_load_power_last()
        self._setup_power_tracking()
        self._room_wait_fresh()
        self.evaluate()

    @callback
    def _on_hour_change(self, _now: Any) -> None:
        if self.active_program:
            self.evaluate(only_if_changed=True)

    @callback
    def _on_eco_timer_end(self, _now: Any) -> None:
        self._remove_eco_timer = None
        self.evaluate()

    def _cancel_eco_timer(self) -> None:
        if self._remove_eco_timer:
            self._remove_eco_timer()
            self._remove_eco_timer = None

    def _schedule_relay_check(self, contact: int) -> None:
        """Stage 2.3: re-check relay feedback after relay_timeout even if no event arrives."""
        if not self.hass:
            return
        attr = "_relay_check_1" if contact == 1 else "_relay_check_2"
        cancel = getattr(self, attr)
        if cancel:
            cancel()

        @callback
        def _check(_now: Any) -> None:
            setattr(self, attr, None)
            if contact == 1:
                self.evaluate(only_if_changed=True)
            else:
                self.sync_output()
                self._notify_if_changed()

        setattr(self, attr, async_call_later(self.hass, self.relay_timeout + 0.5, _check))

    def _cancel_timers(self) -> None:
        for attr in (
            "_remove_hour_listener",
            "_remove_eco_timer",
            "_relay_check_1",
            "_relay_check_2",
            "_remove_power_listener",
            "_remove_power_template",
            "_remove_power_sources",
            "_remove_power_timer",
            "_remove_fresh_timer",
            "_remove_room_timer",
        ):
            cancel = getattr(self, attr, None)
            if cancel:
                try:
                    cancel()
                except Exception:
                    pass
                setattr(self, attr, None)

    def _validate_program_dict(self, prog_id: str, pdata: Any) -> dict[str, Any] | None:
        """Validate program structure and ensure hours has exactly 24 elements (0 or 1)."""
        if not isinstance(pdata, dict):
            _LOGGER.warning("%s: program %s ignored, expected dict", self.name, prog_id)
            return None
        raw_hours = pdata.get("hours")
        if not isinstance(raw_hours, (list, tuple)) or len(raw_hours) != 24:
            _LOGGER.warning("%s: program %s ignored, hours must have exactly 24 elements", self.name, prog_id)
            return None
        valid_hours: list[int] = []
        for h in raw_hours:
            if h in (0, "0", False):
                valid_hours.append(0)
            elif h in (1, "1", True):
                valid_hours.append(1)
            else:
                _LOGGER.warning("%s: program %s ignored, invalid hour value: %r", self.name, prog_id, h)
                return None
        name = pdata.get("name")
        if not isinstance(name, str) or not name.strip():
            name = str(prog_id)
        return {"name": name.strip(), "hours": valid_hours}

    @callback
    def _store_data(self) -> dict:
        """Snapshot of everything persisted to the Home Assistant Store."""
        return {
            "active_program": self.active_program,
            "programs": self.programs,
            "card_settings": self.card_settings,
            "contact_1_enabled": self.contact_1_enabled,
            "contact_2_enabled": self.contact_2_enabled,
            "target_temperature": self.target_temperature,
            "min_target_temperature": self.min_target_temperature,
            "max_target_temperature": self.max_target_temperature,
            "shutdown_contact_1": self.shutdown_contact_1,
            "shutdown_contact_2": self.shutdown_contact_2,
            # Stage 2.6: card settings survive restarts, not only climate restore.
            "hysteresis_on": self.hysteresis_on,
            "hysteresis_off": self.hysteresis_off,
            "eco_temperature": self.eco_temperature,
            "relay_timeout": self.relay_timeout,
            "temp_step": self.temp_step,
            # Stage 5
            "outage_entity": self.outage_entity,
            "power_back_entity": self.power_back_entity,
            "outage_pre_off_min": self.outage_pre_off_min,
            "outage_resume_min": self.outage_resume_min,
            "inverter_template": self.inverter_template,
            "outage_control_enabled": self.outage_control_enabled,
            "preheat_enabled": self.preheat_enabled,
            "preheat_lead_min": self.preheat_lead_min,
            "preheat_delta": self.preheat_delta,
            "preheat_mode": self.preheat_mode,
            "power_mode": self.power_mode,
            "power_allow_1": self._power_allow_1,
            "power_allow_2": self._power_allow_2,
            "planned_outage": self._planned_outage.isoformat() if self._planned_outage else None,
            "inverter_on": self._inverter_on,
            "preheat_heating": self._preheat_heating,
        }

    def _async_save_store(self) -> None:
        """Queue a debounced write to Home Assistant storage.

        Uses Store's own delayed-save: rapid successive calls collapse into
        one disk write after STORE_SAVE_DELAY seconds of quiet, and any
        pending write is still flushed on HA shutdown (see async_stop).
        """
        if not self._store or not self.hass:
            return
        self._store.async_delay_save(self._store_data, STORE_SAVE_DELAY)

    def set_contact_shutdown(self, contact: int, action: str) -> None:
        """Configure contact behavior when Home Assistant shuts down."""
        valid = "turn_off" if str(action) == "turn_off" else "keep"
        if int(contact) == 1:
            self.shutdown_contact_1 = valid
        elif int(contact) == 2:
            self.shutdown_contact_2 = valid
        self._async_save_store()
        self.evaluate()

    async def _async_execute_shutdown_failsafe(self) -> None:
        """Turn off configured contacts when Home Assistant stops."""
        if self._shutdown_executed:
            return
        self._shutdown_executed = True
        self._cancel_timers()
        if self._remove_listener:
            try:
                self._remove_listener()
            except Exception:
                pass
            self._remove_listener = None
        sw1 = self.get_config_or_option(CONF_SWITCH_1)
        if self.shutdown_contact_1 == "turn_off" and sw1:
            domain1 = sw1.split(".")[0] if "." in sw1 else "homeassistant"
            try:
                await self.hass.services.async_call(
                    domain1,
                    "turn_off",
                    {"entity_id": sw1},
                    blocking=True,
                )
                _LOGGER.info("Smart Heating: turned off contact 1 (%s) on HA shutdown", sw1)
            except Exception as err:
                _LOGGER.warning("Could not turn off contact 1 on shutdown: %s", err)
        sw2 = self.get_config_or_option(CONF_SWITCH_2)
        if self.shutdown_contact_2 == "turn_off" and sw2:
            domain2 = sw2.split(".")[0] if "." in sw2 else "homeassistant"
            try:
                await self.hass.services.async_call(
                    domain2,
                    "turn_off",
                    {"entity_id": sw2},
                    blocking=True,
                )
                _LOGGER.info("Smart Heating: turned off contact 2 (%s) on HA shutdown", sw2)
            except Exception as err:
                _LOGGER.warning("Could not turn off contact 2 on shutdown: %s", err)

    async def async_stop(self) -> None:
        """Stop watching source entities and flush any pending store save."""
        if hasattr(self, "_remove_stop_listener") and self._remove_stop_listener:
            self._remove_stop_listener()
            self._remove_stop_listener = None
        if self._remove_shutdown_job:
            try:
                self._remove_shutdown_job()
            except Exception:
                pass
            self._remove_shutdown_job = None
        await self._async_execute_shutdown_failsafe()
        self._cancel_timers()
        if self._remove_listener:
            self._remove_listener()
            self._remove_listener = None
        if self._store and self.hass:
            try:
                await self._store.async_save(self._store_data())
            except Exception as err:
                _LOGGER.warning("Could not persist Smart Heating state on shutdown: %s", err)
        if self._power_last_store and self._power_last:
            try:
                await self._power_last_store.async_save({"last": dict(self._power_last)})
            except Exception as err:  # noqa: BLE001 - only the freshness hint is lost
                _LOGGER.debug("Could not persist the last power values: %s", err)

    @callback
    def _state_changed(self, event: Any) -> None:
        data = getattr(event, "data", {})
        entity_id = data.get("entity_id")
        old_state = data.get("old_state")
        new_state = data.get("new_state")

        state_same = bool(old_state and new_state and old_state.state == new_state.state)
        switch_2_id = self.get_config_or_option(CONF_SWITCH_2)
        core_entities = {
            self.get_config_or_option(CONF_ROOM_TEMPERATURE),
            self.get_config_or_option(CONF_SWITCH_1),
        }

        if switch_2_id and entity_id == switch_2_id:
            if state_same:
                return
            # Stage 2.11: contact 2 is not part of the hysteresis; only mirror it.
            if new_state and new_state.state in ("on", "off"):
                if (
                    time.monotonic() - self._switch_2_cmd_times.get(new_state.state, -OWN_COMMAND_ECHO_WINDOW)
                    < OWN_COMMAND_ECHO_WINDOW
                    and new_state.state != self._desired_2()
                ):
                    # A late echo of our own earlier command (e.g. the pause
                    # ended right after it was sent): not a hand-made switch.
                    self._switch_2_last_sent_time = 0.0
                    self.sync_output()
                    self._notify_if_changed()
                    return
                phys_on = (new_state.state == "on")
                if self.power_hold and not self._power_allow_2:
                    if not phys_on:
                        # Our own stage 5 pause: keep the setting for later.
                        self.sync_output()
                        self._notify_if_changed()
                        return
                    self._power_allow_2 = True
                elif self.power_hold and not phys_on:
                    self._power_allow_2 = False
                if self.contact_2_enabled != phys_on:
                    self.contact_2_enabled = phys_on
                    self._async_save_store()
            self.sync_output()
            self._notify_if_changed()
        elif entity_id in core_entities:
            # Attribute-only updates of the room sensor or relay do not matter here.
            if state_same:
                return
            if entity_id == self.get_config_or_option(CONF_SWITCH_1):
                self._detect_manual_switch_1(old_state, new_state)
            if entity_id == self.get_config_or_option(CONF_ROOM_TEMPERATURE):
                self._room_state_changed(old_state, new_state)
            self.evaluate(only_if_changed=True)
        else:
            # Stage 2.4: weather keeps its state (e.g. "sunny") while its
            # temperature/wind attributes change, so attribute-only updates are
            # not dropped here; the rounded display snapshot filters no-ops.
            # Weather, humidity, outdoor temp etc: no hysteresis re-evaluation, and
            # no entity update at all unless a value the card displays changed.
            snapshot = self._display_snapshot()
            if snapshot != self._display_cache:
                self._display_cache = snapshot
                self._notify_listeners()

    def _desired_1(self) -> str:
        """State contact 1 should have right now."""
        if self.power_hold and not self._power_allow_1:
            return "off"
        if self.enabled and self.contact_1_enabled and self.heating:
            return "on"
        return "off"

    def _desired_2(self) -> str:
        """State contact 2 should have right now."""
        if self.power_hold and not self._power_allow_2:
            return "off"
        return "on" if self.contact_2_enabled else "off"

    @property
    def power_hold(self) -> bool:
        """Automatic switching paused by the outage schedule or the inverter."""
        return self.power_mode in POWER_HOLD_MODES

    @callback
    def _detect_manual_switch_1(self, old_state: Any, new_state: Any) -> None:
        """Contact 1 flipped by its own button (or another source): that wins.

        The device button works like the card's contact 1 button. Off -> contact
        1 is disabled, so the thermostat does not switch it straight back on.
        On -> contact 1 (and the climate, if it was off) is enabled and from
        then on the thermostat drives it by the room temperature as usual.
        During a stage 5 pause the switch-on is kept as a hand-made exception.
        """
        if self._shutdown_executed or not self._restored:
            return
        if not old_state or not new_state:
            return
        if old_state.state not in ("on", "off") or new_state.state not in ("on", "off"):
            return
        now = time.monotonic()
        if now - self._switch_1_cmd_time < OWN_COMMAND_ECHO_WINDOW:
            return
        if new_state.state == self._desired_1():
            return
        if new_state.state == "on":
            self.contact_1_enabled = True
            self.enabled = True
            if self.power_hold:
                self._power_allow_1 = True
            # The relay is on now: keep heating until the off threshold.
            self.heating = True
        else:
            self.heating = False
            self.contact_1_enabled = False
            self._power_allow_1 = False
        self._async_save_store()
        self._switch_1_requested_state = new_state.state
        self._switch_1_requested_time = now
        self._switch_1_last_sent_time = 0.0
        _LOGGER.info("%s: contact 1 switched %s outside Smart Heating", self.name, new_state.state)

    # -- control loop ------------------------------------------------------

    def _read_float(self, key: str) -> float | None:
        entity_id = self.get_config_or_option(key)
        state = self.hass.states.get(entity_id) if entity_id else None
        if not state or state.state in UNAVAILABLE_STATES:
            return None
        try:
            return float(state.state)
        except (TypeError, ValueError):
            _LOGGER.debug("%s: cannot read a number from %s", self.name, entity_id)
            return None

    @callback
    def evaluate(self, only_if_changed: bool = False) -> None:
        """Re-read the room sensor, apply hysteresis and drive the output switch.

        If the room sensor is unavailable, heating is forced off rather than
        left at its last value: a stuck-on boiler with no working thermostat
        is a real hazard, an idle one is just an inconvenience.

        ``only_if_changed`` (event-driven calls) skips the entity update when
        nothing the entities expose changed.
        """
        if self._shutdown_executed:
            return
        self.room_temperature = self._read_float(CONF_ROOM_TEMPERATURE)
        if not self._restored:
            # Stage 2.0: wait for the restored heat/off mode before switching relays.
            if only_if_changed:
                self._notify_if_changed()
            else:
                self._notify_listeners()
            return
        try:
            if not self.enabled or not self.contact_1_enabled:
                self.heating = False
                self.sync_output()
                return
            if self.room_temperature is None:
                if self.heating:
                    _LOGGER.warning(
                        "%s: room sensor unavailable, turning heating off as a fail-safe",
                        self.name,
                    )
                self.heating = False
                self.sync_output()
                return
            target = self.effective_target_temperature
            switch_1_id = self.get_config_or_option(CONF_SWITCH_1)
            s1_state = self.hass.states.get(switch_1_id) if switch_1_id else None
            is_phys_on = (s1_state.state == "on") if s1_state else False

            if self._preheat_pending and self.power_mode == POWER_PREHEAT:
                # One check when the pre-heat window opens: warm up before the outage.
                self._preheat_pending = False
                if not self.heating and self._preheat_wanted(target):
                    _LOGGER.info(
                        "%s: pre-heat before the outage (room %.2f, target %.2f)",
                        self.name, self.room_temperature, target,
                    )
                    self.heating = True
                    self._preheat_heating = True

            # During a stage 5 pause a relay that is still on (our turn-off is on
            # its way) does not mean heating.
            if (
                is_phys_on
                and not self.heating
                and not (self.power_hold and not self._power_allow_1)
                and self.room_temperature < self._off_threshold(target)
            ):
                self.heating = True

            if self.heating and self.room_temperature >= self._off_threshold(target):
                self.heating = False
            elif not self.heating and self.room_temperature <= self._on_threshold(target):
                self.heating = True
            if not self.heating:
                self._preheat_heating = False
            self.sync_output()
        finally:
            if only_if_changed:
                self._notify_if_changed()
            else:
                self._notify_listeners()

    @callback
    def sync_output(self) -> None:
        """Push the desired state to both output switches, if configured."""
        if self._shutdown_executed or not self._restored:
            return
        now = time.monotonic()
        cooldown = 2.0

        switch_1_id = self.get_config_or_option(CONF_SWITCH_1)
        if switch_1_id:
            desired_1 = self._desired_1()
            current_1 = self.hass.states.get(switch_1_id)
            if current_1:
                if current_1.state in ("unavailable", "unknown"):
                    self.relay_mismatch_1 = False
                    self.relay_warning = f"Switch 1 is {current_1.state}"
                    self._relay_1_warned = False
                    self._switch_1_last_sent_time = 0.0
                else:
                    if self._switch_1_requested_state != desired_1:
                        self._switch_1_requested_state = desired_1
                        self._switch_1_requested_time = now
                        self._switch_1_last_sent_time = 0.0

                    if current_1.state != desired_1:
                        if (now - self._switch_1_last_sent_time) >= cooldown:
                            self._switch_1_last_sent_time = now
                            self._switch_1_cmd_time = now
                            self.hass.async_create_task(
                                self.hass.services.async_call(
                                    _service_domain(switch_1_id),
                                    "turn_on" if desired_1 == "on" else "turn_off",
                                    {"entity_id": switch_1_id},
                                )
                            )
                            self._schedule_relay_check(1)
                        if self.enabled and self.contact_1_enabled and (now - self._switch_1_requested_time) > self.relay_timeout:
                            self.relay_mismatch_1 = True
                            self.relay_warning = f"Switch 1 mismatch: expected {desired_1}, got {current_1.state}"
                            if not getattr(self, "_relay_1_warned", False):
                                _LOGGER.warning(self.relay_warning)
                                self._relay_1_warned = True
                    else:
                        self.relay_mismatch_1 = False
                        self.relay_warning = None
                        self._relay_1_warned = False
                        self._switch_1_last_sent_time = 0.0
            if not self.enabled or not self.contact_1_enabled:
                self.relay_mismatch_1 = False
                self.relay_warning = None
                self._relay_1_warned = False

        switch_2_id = self.get_config_or_option(CONF_SWITCH_2)
        if switch_2_id:
            desired_2 = self._desired_2()
            current_2 = self.hass.states.get(switch_2_id)
            if current_2:
                if current_2.state in ("unavailable", "unknown"):
                    self.relay_mismatch_2 = False
                    self.relay_warning_2 = f"Switch 2 is {current_2.state}"
                    self._relay_2_warned = False
                    self._switch_2_last_sent_time = 0.0
                else:
                    if self._switch_2_requested_state != desired_2:
                        self._switch_2_requested_state = desired_2
                        self._switch_2_requested_time = now
                        self._switch_2_last_sent_time = 0.0

                    if current_2.state != desired_2:
                        if (now - self._switch_2_last_sent_time) >= cooldown:
                            self._switch_2_last_sent_time = now
                            self._switch_2_cmd_times[desired_2] = now
                            self.hass.async_create_task(
                                self.hass.services.async_call(
                                    _service_domain(switch_2_id),
                                    "turn_on" if desired_2 == "on" else "turn_off",
                                    {"entity_id": switch_2_id},
                                )
                            )
                            self._schedule_relay_check(2)
                        if (now - self._switch_2_requested_time) > self.relay_timeout:
                            self.relay_mismatch_2 = True
                            self.relay_warning_2 = f"Switch 2 mismatch: expected {desired_2}, got {current_2.state}"
                            if not getattr(self, "_relay_2_warned", False):
                                _LOGGER.warning(self.relay_warning_2)
                                self._relay_2_warned = True
                    else:
                        self.relay_mismatch_2 = False
                        self.relay_warning_2 = None
                        self._relay_2_warned = False
                        self._switch_2_last_sent_time = 0.0

    # -- stage 5: power outage schedule and inverter -----------------------

    def _load_power_store(self, stored: dict) -> None:
        for key in ("outage_entity", "power_back_entity", "inverter_template"):
            value = stored.get(key)
            setattr(self, key, str(value).strip() if value else None)
        for key in ("outage_pre_off_min", "outage_resume_min"):
            if key in stored:
                try:
                    setattr(self, key, int(clamp(float(stored[key]), 0, MAX_OUTAGE_MINUTES)))
                except (TypeError, ValueError):
                    pass
        for key in ("outage_control_enabled", "preheat_enabled"):
            if key in stored:
                setattr(self, key, bool(stored[key]))
        self._set_preheat_numbers(stored)
        mode = stored.get("power_mode")
        if mode == POWER_PREHEAT:
            # Already checked before the restart; do not check again.
            self.power_mode = mode
            self._preheat_heating = bool(stored.get("preheat_heating"))
        if mode in POWER_HOLD_MODES:
            self.power_mode = mode
            self._power_allow_1 = bool(stored.get("power_allow_1"))
            self._power_allow_2 = bool(stored.get("power_allow_2"))
        self._inverter_on = bool(stored.get("inverter_on"))
        planned = stored.get("planned_outage")
        self._planned_outage = dt_util.parse_datetime(planned) if isinstance(planned, str) else None

    def _preheat_wanted(self, target: float) -> bool:
        """Pre-heat check: is the room below the threshold of the chosen mode?"""
        room = self.room_temperature
        if self.preheat_mode == "off_delta":
            return round(target + self.hysteresis_off - room, 2) > 0
        if self.preheat_mode == "above":
            return round(target + self.preheat_delta - room, 2) >= 0
        return round(target - room, 2) >= self.preheat_delta

    def _turn_off_delta(self) -> float:
        """Turn-off point above the target; a pre-heat "above" heats at least to its value."""
        if self._preheat_heating and self.preheat_mode == "above":
            return max(self.hysteresis_off, self.preheat_delta)
        return self.hysteresis_off

    def _on_threshold(self, target: float) -> float:
        """Turn-on point, rounded to 0.01 (22.2 - 0.1 must be 22.1, not 22.0999...)."""
        return round(target - self.hysteresis_on, 2)

    def _off_threshold(self, target: float) -> float:
        """Turn-off point, rounded to 0.01 (16.1 + 0.1 must be 16.2, not 16.200...01)."""
        return round(target + self._turn_off_delta(), 2)

    def _set_preheat_numbers(self, source: dict) -> None:
        if source.get("preheat_mode") in PREHEAT_MODES:
            self.preheat_mode = source["preheat_mode"]
        if source.get("preheat_lead_min") not in (None, ""):
            try:
                self.preheat_lead_min = int(clamp(float(source["preheat_lead_min"]), 1, MAX_OUTAGE_MINUTES))
            except (TypeError, ValueError):
                pass
        if source.get("preheat_delta") not in (None, ""):
            try:
                self.preheat_delta = round(
                    clamp(float(source["preheat_delta"]), MIN_PREHEAT_DELTA, MAX_PREHEAT_DELTA), 2
                )
            except (TypeError, ValueError):
                pass

    @property
    def preheat_active(self) -> bool:
        """Pre-heat is configured and usable (needs the schedule control on)."""
        return bool(
            self.outage_control_enabled
            and self.preheat_enabled
            and self.preheat_lead_min > self.outage_pre_off_min
        )

    def set_power_outage(self, **settings: Any) -> None:
        """Change outage / inverter settings; an empty value clears a setting."""
        old_template = self.inverter_template
        for key in ("outage_entity", "power_back_entity", "inverter_template"):
            if key in settings:
                value = settings[key]
                setattr(self, key, str(value).strip() if value not in (None, "") and str(value).strip() else None)
        for key in ("outage_control_enabled", "preheat_enabled"):
            if key in settings:
                setattr(self, key, bool(settings[key]))
        self._set_preheat_numbers(settings)
        for key in ("outage_pre_off_min", "outage_resume_min"):
            if key in settings and settings[key] not in (None, ""):
                setattr(self, key, int(clamp(float(settings[key]), 0, MAX_OUTAGE_MINUTES)))
        if "outage_entity" in settings:
            self._planned_outage = None
        template_changed = self.inverter_template != old_template
        if template_changed:
            self._inverter_on = False
            self.power_template_error = None
        self._async_save_store()
        # Saving other settings keeps the fresh-data gate as it is.
        self._setup_power_tracking(restart_gate=template_changed)
        self._notify_if_changed()

    def _setup_power_tracking(self, restart_gate: bool = True) -> None:
        """(Re)subscribe to the outage entities and the inverter template."""
        attrs = ["_remove_power_listener", "_remove_power_template"]
        if restart_gate:
            attrs.append("_remove_power_sources")
        for attr in attrs:
            cancel = getattr(self, attr)
            if cancel:
                cancel()
                setattr(self, attr, None)
        if not self.hass:
            return
        entities = [e for e in (self.outage_entity, self.power_back_entity) if e]
        if entities:
            self._remove_power_listener = async_track_state_change_event(
                self.hass, entities, self._on_power_entity_change
            )
        if self.inverter_template:
            template = Template(self.inverter_template, self.hass)
            if restart_gate:
                self._start_fresh_gate(template)
            self._track_inverter_template()
        else:
            self.power_wait_data = False
            self._cancel_fresh_timeout()
        self._update_power_mode()

    async def _async_load_power_last(self) -> None:
        if not self._power_last_store:
            return
        try:
            stored = await self._power_last_store.async_load()
        except Exception:  # noqa: BLE001 - a broken file only loses the hint
            stored = None
        if isinstance(stored, dict) and isinstance(stored.get("last"), dict):
            self._power_last = {str(k): str(v) for k, v in stored["last"].items()}

    def _remember_power_value(self, entity_id: str, value: str) -> None:
        if self._power_last.get(entity_id) == value:
            return
        self._power_last[entity_id] = value
        if self._power_last_store:
            self._power_last_store.async_delay_save(lambda: {"last": dict(self._power_last)}, 30)

    def _room_wait_fresh(self) -> None:
        """Treat the current room value as unconfirmed until the sensor reports a new one."""
        self.room_temperature_fresh = False
        if self._remove_room_timer or not self.hass:
            return
        self._remove_room_timer = async_call_later(
            self.hass, FRESH_DATA_MAX_WAIT_MIN * 60, self._on_room_timeout
        )

    def _room_confirmed(self) -> None:
        self.room_temperature_fresh = True
        if self._remove_room_timer:
            self._remove_room_timer()
            self._remove_room_timer = None

    @callback
    def _on_room_timeout(self, _now: Any = None) -> None:
        # A sensor that reports only on change may keep a steady value: after
        # the wait limit the current value is trusted.
        self._remove_room_timer = None
        if self._read_float(CONF_ROOM_TEMPERATURE) is not None:
            self.room_temperature_fresh = True
            self._notify_if_changed()

    @callback
    def _room_state_changed(self, old_state: Any, new_state: Any) -> None:
        def valid(st: Any) -> bool:
            return bool(st) and st.state not in UNAVAILABLE_STATES
        if not valid(new_state):
            self._room_wait_fresh()
        elif valid(old_state) and old_state.state != new_state.state:
            # A real new reading from the sensor (not a value restored at start).
            self._room_confirmed()

    def _arm_fresh_timeout(self) -> None:
        """Stop waiting for fresh data after FRESH_DATA_MAX_WAIT_MIN at most."""
        if self._remove_fresh_timer or not self.hass:
            return
        self._remove_fresh_timer = async_call_later(
            self.hass, FRESH_DATA_MAX_WAIT_MIN * 60, self._on_fresh_timeout
        )

    def _cancel_fresh_timeout(self) -> None:
        if self._remove_fresh_timer:
            self._remove_fresh_timer()
            self._remove_fresh_timer = None

    @callback
    def _on_fresh_timeout(self, _now: Any = None) -> None:
        self._remove_fresh_timer = None
        if not self.power_wait_data:
            return
        # A plug that reports only on change can keep a steady grid voltage for
        # a long time: after the wait limit its current value is trusted.
        _LOGGER.warning(
            "%s: no new values from %s for %s min, trusting the current ones",
            self.name, sorted(self._power_suspect) or sorted(self._power_sources), FRESH_DATA_MAX_WAIT_MIN,
        )
        self._power_suspect = {}
        self.power_wait_data = False
        self._track_inverter_template()
        self._update_power_mode()

    def _stale_aware(self) -> bool:
        """The template skips stale sources itself (uses the `stale` variable)."""
        return bool(self.inverter_template and re.search(r"\bstale\b", self.inverter_template))

    def _power_variables(self) -> dict[str, Any]:
        # Sources whose value may be an old cached one; a template can skip them.
        return {"stale": sorted(self._power_suspect)}

    def _render_inverter_template(self) -> Any:
        try:
            return Template(self.inverter_template, self.hass).async_render(
                self._power_variables(), parse_result=False
            )
        except TemplateError as err:
            return err

    def _track_inverter_template(self) -> None:
        """(Re)subscribe to the template result with the current `stale` list."""
        if self._remove_power_template:
            self._remove_power_template()
            self._remove_power_template = None
        if not self.hass or not self.inverter_template:
            return
        self._apply_inverter_result(self._render_inverter_template(), log=True)
        template = Template(self.inverter_template, self.hass)
        info = async_track_template_result(
            self.hass, [TrackTemplate(template, self._power_variables())], self._on_inverter_template
        )
        self._remove_power_template = info.async_remove

    def _start_fresh_gate(self, template: Template) -> None:
        """Wait for new values of the template's entities before trusting "grid"."""
        try:
            sources = set(template.async_render_to_info().entities)
        except Exception:  # noqa: BLE001 - the template error is reported elsewhere
            sources = set()
        self._power_sources = sources
        self._power_fresh = set()
        self._power_suspect = {}
        self._cancel_fresh_timeout()
        for entity_id in sources:
            state = self.hass.states.get(entity_id)
            if state is not None and state.state not in UNAVAILABLE_STATES:
                last = self._power_last.get(entity_id)
                if last is not None and state.state != last:
                    # Another value than the last one seen (before a restart): a new reading.
                    self._power_fresh.add(entity_id)
                else:
                    self._power_suspect[entity_id] = state.state
                self._remember_power_value(entity_id, state.state)
        # A template without entities cannot be checked for freshness.
        self.power_wait_data = bool(sources)
        if self.power_wait_data:
            self._remove_power_sources = async_track_state_change_event(
                self.hass, list(sources), self._on_power_source_change
            )
            if self._power_fresh and (self._stale_aware() or not self._power_suspect):
                # Fresh at the start already: decide right away.
                self._after_power_source_change(self._stale_aware(), set(self._power_suspect))
                return
            _LOGGER.info("%s: inverter template: waiting for fresh data from %s", self.name, sorted(sources))
            self._arm_fresh_timeout()
            return

    @callback
    def _on_power_source_change(self, event: Any) -> None:
        data = getattr(event, "data", {})
        entity_id = data.get("entity_id")
        old_state, new_state = data.get("old_state"), data.get("new_state")
        if entity_id not in self._power_sources:
            return
        new = new_state.state if new_state is not None else None
        old = old_state.state if old_state is not None else None
        stale_aware = self._stale_aware()
        stale_before = set(self._power_suspect)
        if new is None or new in UNAVAILABLE_STATES:
            # Gone: not waited for; its first value after coming back is suspect.
            self._power_suspect.pop(entity_id, None)
            self._power_fresh.discard(entity_id)
            self._after_power_source_change(stale_aware, stale_before)
            return
        last = self._power_last.get(entity_id)
        self._remember_power_value(entity_id, new)
        if old is None or old in UNAVAILABLE_STATES:
            if last is not None and new != last:
                # Back with another value than before it went away: a new reading.
                self._power_suspect.pop(entity_id, None)
                self._power_fresh.add(entity_id)
            else:
                self._power_suspect[entity_id] = new
                self._power_fresh.discard(entity_id)
                # Another fresh source still decides when the template skips stale ones.
                if not self.power_wait_data and not (stale_aware and self._power_fresh):
                    self.power_wait_data = True
                    _LOGGER.info("%s: %s is back, waiting for its fresh data", self.name, entity_id)
                    self._arm_fresh_timeout()
                    self._update_power_mode()
                self._after_power_source_change(stale_aware, stale_before)
                return
        else:
            suspect = self._power_suspect.get(entity_id)
            if suspect is not None and new != suspect:
                self._power_suspect.pop(entity_id, None)
                self._power_fresh.add(entity_id)
            elif suspect is None and new != old:
                self._power_fresh.add(entity_id)
        self._after_power_source_change(stale_aware, stale_before)

    def _after_power_source_change(self, stale_aware: bool, stale_before: set[str]) -> None:
        if self.power_wait_data:
            # One fresh source is enough for a template that skips stale ones;
            # other templates wait for every source.
            ready = bool(self._power_fresh) and (stale_aware or not self._power_suspect)
            if not ready:
                if stale_aware and set(self._power_suspect) != stale_before:
                    self._track_inverter_template()
                return
            # Decide with the fresh value now, before the template tracker runs,
            # so a stale "grid" never wins for a moment.
            if stale_aware:
                self._track_inverter_template()
                result: Any = self._render_inverter_template()
            else:
                result = self._render_inverter_template()
                self._apply_inverter_result(result, log=True)
            if parse_template_bool(result) is None:
                return
            self.power_wait_data = False
            self._cancel_fresh_timeout()
            _LOGGER.info(
                "%s: fresh power data received: %s", self.name, "inverter" if self._inverter_on else "grid"
            )
            self._update_power_mode()
            return
        if stale_aware and set(self._power_suspect) != stale_before:
            self._track_inverter_template()
            self._update_power_mode()

    @callback
    def _on_power_entity_change(self, event: Any) -> None:
        data = getattr(event, "data", {})
        old_state, new_state = data.get("old_state"), data.get("new_state")
        if old_state and new_state and old_state.state == new_state.state:
            return
        self._update_power_mode()

    @callback
    def _on_inverter_template(self, _event: Any, updates: list[Any]) -> None:
        # Called only when the rendered result changes, not on every voltage update.
        if not updates:
            return
        # A template that skips stale sources is rendered with the current
        # `stale` list (the tracker may still hold the list it was set up with).
        result = self._render_inverter_template() if self._stale_aware() else updates[-1].result
        self._apply_inverter_result(result, log=True)
        self._update_power_mode()

    def _apply_inverter_result(self, result: Any, log: bool = False) -> None:
        value = parse_template_bool(result)
        if value is None and self.power_wait_data and not isinstance(result, Exception):
            # No trusted source yet (all skipped as stale): just waiting, not an error.
            self.power_template_error = None
            return
        if value is None:
            # User decision 2026-12-14: keep the previous state on errors/unavailable.
            error = str(result) if isinstance(result, Exception) else f"result: {result}"
            if error != self.power_template_error and log:
                _LOGGER.warning(
                    "%s: inverter template %s, keeping previous state (%s)",
                    self.name, error, "inverter" if self._inverter_on else "grid",
                )
            self.power_template_error = error
            return
        self.power_template_error = None
        if value != self._inverter_on:
            self._inverter_on = value
            self._async_save_store()

    def _read_outage_time(self) -> datetime | None:
        return self._read_time_entity(self.outage_entity)

    def _power_real_outage(self) -> bool:
        """Is the house running on the inverter right now?

        Only the user's template decides (the schedule may say "outage" while
        the grid is still there).
        """
        return bool(self.inverter_template and (self._inverter_on or self.power_wait_data))

    def _read_time_entity(self, entity_id: str | None) -> datetime | None:
        if not entity_id or not self.hass:
            return None
        state = self.hass.states.get(entity_id)
        if not state or state.state in UNAVAILABLE_STATES:
            return None
        parsed = dt_util.parse_datetime(state.state)
        if parsed is None:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt_util.DEFAULT_TIME_ZONE)
        return dt_util.as_utc(parsed)

    def _compute_power_mode(self, now: datetime) -> tuple[str, datetime | None]:
        resume = timedelta(minutes=self.outage_resume_min)
        pre_off = timedelta(minutes=self.outage_pre_off_min)
        sensor = self._read_outage_time()
        stored = self._planned_outage
        candidates = [sensor] if sensor is not None else []
        # The sensor jumps to the next outage (or "unknown") once one starts:
        # keep the current one until its resume time has passed. Before its
        # window a stored time is dropped, so a moved or cancelled outage wins.
        if stored is not None and stored - pre_off <= now < stored + resume:
            candidates.append(stored)
        active = [t for t in candidates if t + resume > now]
        self._planned_outage = (
            min(active) if active and self.outage_entity and self.outage_control_enabled else None
        )
        if self._power_real_outage():
            return POWER_INVERTER, None
        planned = self._planned_outage
        if planned is not None and planned - pre_off <= now < planned + resume:
            return POWER_PRE_OUTAGE, planned + resume
        if (
            planned is not None
            and self.preheat_active
            and planned - timedelta(minutes=self.preheat_lead_min) <= now < planned - pre_off
        ):
            return POWER_PREHEAT, None
        return POWER_NORMAL, None

    def _schedule_power_timer(self, now: datetime) -> None:
        if self._remove_power_timer:
            self._remove_power_timer()
            self._remove_power_timer = None
        planned = self._planned_outage
        if planned is None or not self.hass:
            return
        points = [
            planned - timedelta(minutes=self.outage_pre_off_min),
            planned - timedelta(minutes=self.preheat_lead_min) if self.preheat_active else planned,
            planned + timedelta(minutes=self.outage_resume_min),
        ]
        future = [p for p in points if p > now]
        if future:
            self._remove_power_timer = async_track_point_in_utc_time(
                self.hass, self._on_power_timer, min(future)
            )

    @callback
    def _on_power_timer(self, _now: Any) -> None:
        self._remove_power_timer = None
        self._update_power_mode()

    @callback
    def _update_power_mode(self) -> None:
        if self._shutdown_executed or not self.hass:
            return
        now = dt_util.utcnow()
        previous_planned = self._planned_outage
        mode, _resume = self._compute_power_mode(now)
        self._schedule_power_timer(now)
        changed = previous_planned != self._planned_outage
        if mode != self.power_mode:
            was_hold = self.power_hold
            _LOGGER.info("%s: power mode %s -> %s", self.name, self.power_mode, mode)
            self._preheat_pending = mode == POWER_PREHEAT
            if self.power_mode == POWER_PREHEAT and self._preheat_heating:
                # Pre-heat ends at the scheduled turn-off; afterwards the
                # usual hysteresis decides again.
                self._preheat_heating = False
                self.heating = False
            self.power_mode = mode
            if self.power_hold != was_hold:
                # Entering or leaving the pause: hand-made exceptions start over.
                self._power_allow_1 = False
                self._power_allow_2 = False
            changed = True
        if changed:
            self._async_save_store()
        if self._restored:
            self.evaluate(only_if_changed=True)
        else:
            self._notify_if_changed()

    def _power_attributes(self) -> dict[str, Any]:
        resume_at = None
        if self.power_mode == POWER_PRE_OUTAGE and self._planned_outage:
            resume_at = (self._planned_outage + timedelta(minutes=self.outage_resume_min)).isoformat()
        return {
            "power_mode": self.power_mode,
            "power_resume_at": resume_at,
            "power_outage_at": self._planned_outage.isoformat() if self._planned_outage else None,
            # Raw schedule times for the card's "off at / back at" line.
            "power_next_outage": _iso(self._read_outage_time()),
            "power_back_at": _iso(self._read_time_entity(self.power_back_entity)),
            "power_template_error": self.power_template_error,
            "power_wait_data": self.power_wait_data,
            "outage_entity": self.outage_entity,
            "power_back_entity": self.power_back_entity,
            "outage_pre_off_min": self.outage_pre_off_min,
            "outage_resume_min": self.outage_resume_min,
            "inverter_template": self.inverter_template,
            "outage_control_enabled": self.outage_control_enabled,
            "preheat_enabled": self.preheat_enabled,
            "preheat_lead_min": self.preheat_lead_min,
            "preheat_delta": self.preheat_delta,
            "preheat_mode": self.preheat_mode,
            "power_preheat_at": (
                _iso(self._planned_outage - timedelta(minutes=self.preheat_lead_min))
                if self._planned_outage and self.preheat_active else None
            ),
        }

    # -- setters used by the entities -------------------------------------

    def set_enabled(self, enabled: bool) -> None:
        """Turn the hysteresis control on or off."""
        was_enabled = self.enabled
        self.enabled = enabled
        if not enabled:
            self.heating = False
            self.contact_2_enabled = False
            self.sync_output()
            self._async_save_store()
            self._notify_listeners()
            return
        if not was_enabled and self.contact_1_enabled:
            target = self.effective_target_temperature
            self.room_temperature = self._read_float(CONF_ROOM_TEMPERATURE)
            switch_1_id = self.get_config_or_option(CONF_SWITCH_1)
            s1_state = self.hass.states.get(switch_1_id) if switch_1_id else None
            is_phys_on = (s1_state.state == "on") if s1_state else False
            if self.room_temperature is not None:
                if is_phys_on and self.room_temperature < round(target + self.hysteresis_off, 2):
                    self.heating = True
                elif self.room_temperature < target:
                    self.heating = True
        self.evaluate()

    def set_contact_1(self, enabled: bool) -> None:
        """Enable or disable contact 1 smart thermostat control.
        
        LOGIC NOTE:
        Block 1 toggles automatic heating regulation (target / eco temp + hysteresis).
        - When Block 1 is ON: Thermostat algorithm controls Contact 1 relay.
        - When Block 1 is OFF: Contact 1 relay remains OFF / released; thermostat operates purely as visual card.
        """
        self.contact_1_enabled = bool(enabled)
        if self.power_hold:
            self._power_allow_1 = bool(enabled)
        self.evaluate()
        self._async_save_store()

    def set_contact_2(self, enabled: bool) -> None:
        """Enable or disable contact 2 programmer bypass.
        
        LOGIC NOTE:
        Block 2 represents an external programmer line or secondary boiler control.
        - Synchronized bidirectionally with physical switch 2.
        - Toggled ONLY manually (card button or physical device switch).
        - State is persistently remembered across restarts.
        """
        self.contact_2_enabled = bool(enabled)
        if self.power_hold:
            self._power_allow_2 = bool(enabled)
        self.sync_output()
        self._notify_listeners()
        self._async_save_store()

    def set_target(self, value: float) -> None:
        """Change the target temperature and re-evaluate."""
        self.target_temperature = clamp(float(value), self.min_target_temperature, self.max_target_temperature)
        self.evaluate()
        self._async_save_store()

    def set_min_target_temperature(self, value: float) -> None:
        """Change the minimum allowed target temperature and re-evaluate."""
        self.min_target_temperature = clamp(float(value), MIN_TARGET, MAX_TARGET)
        if self.min_target_temperature > self.max_target_temperature:
            self.max_target_temperature = self.min_target_temperature
        self.target_temperature = clamp(self.target_temperature, self.min_target_temperature, self.max_target_temperature)
        self.evaluate()
        self._async_save_store()

    def set_max_target_temperature(self, value: float) -> None:
        """Change the maximum allowed target temperature and re-evaluate."""
        self.max_target_temperature = clamp(float(value), MIN_TARGET, MAX_TARGET)
        if self.max_target_temperature < self.min_target_temperature:
            self.min_target_temperature = self.max_target_temperature
        self.target_temperature = clamp(self.target_temperature, self.min_target_temperature, self.max_target_temperature)
        self.evaluate()
        self._async_save_store()

    @property
    def hysteresis(self) -> float:
        """Legacy single hysteresis alias (points to hysteresis_on)."""
        return self.hysteresis_on

    def set_hysteresis(self, value: float) -> None:
        """Change the hysteresis band and re-evaluate."""
        self.set_hysteresis_on(value)

    def set_hysteresis_on(self, value: float) -> None:
        """Change the turn-on delta and re-evaluate."""
        self.hysteresis_on = clamp(float(value), MIN_HYSTERESIS_ON, MAX_HYSTERESIS_ON)
        self._async_save_store()
        self.evaluate()

    def set_hysteresis_off(self, value: float) -> None:
        """Change the turn-off delta and re-evaluate."""
        self.hysteresis_off = clamp(float(value), MIN_HYSTERESIS_OFF, MAX_HYSTERESIS_OFF)
        self._async_save_store()
        self.evaluate()


    @property
    def effective_target_temperature(self) -> float:
        """Target temperature taking into account eco timer or active schedule.

        When no program is explicitly selected, the card runs directly on
        the manual target temperature.
        """
        now_ts = time.time()
        if self.eco_timer_until and now_ts < self.eco_timer_until:
            return self.eco_temperature
        if self.active_program and self.active_program in self.programs:
            prog = self.programs[self.active_program]
            hours = prog.get("hours", [])
            cur_hour = dt_util.now().hour
            if 0 <= cur_hour < len(hours) and hours[cur_hour] == 0:
                return self.eco_temperature
        return self.target_temperature

    def set_eco_temperature(self, value: float) -> None:
        """Change the eco target temperature and re-evaluate."""
        self.eco_temperature = clamp(float(value), MIN_ECO_TEMPERATURE, MAX_ECO_TEMPERATURE)
        self._async_save_store()
        self.evaluate()

    def set_relay_timeout(self, value: float) -> None:
        """Set verification timeout in seconds for relay feedback."""
        self.relay_timeout = clamp(float(value), MIN_RELAY_TIMEOUT, MAX_RELAY_TIMEOUT)
        self._async_save_store()
        self.evaluate()

    def set_temp_step(self, value: float) -> None:
        """Set the target-temperature adjustment step used by the +/- buttons."""
        self.temp_step = clamp(float(value), MIN_TEMP_STEP, MAX_TEMP_STEP)
        self._async_save_store()
        self._notify_listeners()

    def set_card_settings(self, settings: Any, replace: bool = False) -> None:
        """Merge (or replace) the card preferences shared by every browser."""
        patch = sanitize_card_settings(settings)
        merged = patch if replace else sanitize_card_settings({**self.card_settings, **patch})
        if merged == self.card_settings:
            return
        self.card_settings = merged
        self._async_save_store()
        self._notify_listeners()

    def _backup_store(self) -> Store | None:
        """Store that keeps the settings of a removed entry for a re-added one."""
        unique_id = getattr(self.entry, "unique_id", None)
        if not self.hass or not unique_id:
            return None
        return Store(self.hass, 1, f"smart_heating_backup_{unique_id}")

    async def _async_load_backup(self) -> dict | None:
        """Settings saved when an entry with the same name was removed."""
        backup = self._backup_store()
        if backup is None:
            return None
        try:
            data = await backup.async_load()
        except Exception as err:
            _LOGGER.warning("Could not read Smart Heating backup: %s", err)
            return None
        if not isinstance(data, dict):
            return None
        _LOGGER.info("%s: settings restored from the backup of a removed entry", self.name)
        try:
            await backup.async_remove()
        except Exception:
            pass
        return data

    async def async_backup_for_reinstall(self) -> None:
        """Keep the settings when the entry is removed, for a later re-add."""
        backup = self._backup_store()
        if backup is None:
            return
        data = None
        if self._store:
            try:
                data = await self._store.async_load()
            except Exception:
                data = None
        if not isinstance(data, dict):
            data = self._store_data()
        try:
            await backup.async_save(data)
        except Exception as err:
            _LOGGER.warning("Could not back up Smart Heating settings: %s", err)

    def set_program(self, program_id: Any = ..., programs: dict[str, Any] | None = None) -> None:
        """Activate a schedule program or deactivate (None / 'none'), or update programs list."""
        if programs is not None:
            if isinstance(programs, dict):
                cleaned: dict[str, Any] = {}
                for pid, pdata in programs.items():
                    validated = self._validate_program_dict(str(pid), pdata)
                    if validated is not None:
                        cleaned[str(pid)] = validated
                if cleaned:
                    self.programs = cleaned
            else:
                _LOGGER.warning("%s: invalid programs dictionary: %r", self.name, programs)

            if "P1" not in self.programs:
                self.programs["P1"] = {
                    "name": "P1",
                    "hours": [0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 0],
                }
            if self.active_program and self.active_program not in self.programs:
                self.active_program = None

        if program_id is not ...:
            if program_id in (None, "", "none", "off", "null"):
                self.active_program = None
            elif str(program_id) in self.programs:
                self.active_program = str(program_id)
            else:
                _LOGGER.warning("%s: attempted to activate unknown program %r", self.name, program_id)

        self._async_save_store()
        self.evaluate()

    def set_eco_timer(self, minutes: int) -> None:
        """Set temporary eco mode for N minutes (0 to cancel)."""
        self._cancel_eco_timer()
        if minutes <= 0:
            self.eco_timer_until = None
        else:
            self.eco_timer_until = time.time() + (minutes * 60)
            if self.hass:
                # Stage 2.2: leave Eco exactly when the timer ends.
                self._remove_eco_timer = async_track_point_in_utc_time(
                    self.hass,
                    self._on_eco_timer_end,
                    dt_util.utc_from_timestamp(self.eco_timer_until + 0.1),
                )
        self.evaluate()

    # -- card-facing data --------------------------------------------------

    def source_value(self, key: str) -> str | None:
        """Raw state of an optional source entity, or None when unusable."""
        entity_id = self.get_config_or_option(key)
        state = self.hass.states.get(entity_id) if entity_id else None
        if not state or state.state in UNAVAILABLE_STATES:
            return None
        return state.state

    def weather_attr(self, attr_name: str) -> Any:
        """Read attribute from configured weather entity."""
        entity_id = self.get_config_or_option(CONF_WEATHER)
        state = self.hass.states.get(entity_id) if entity_id else None
        if not state or state.state in UNAVAILABLE_STATES:
            return None
        if attr_name == "state":
            return state.state
        return state.attributes.get(attr_name)

    def _contact_alert_info(self, contact_num: int) -> dict[str, Any] | None:
        """Machine-readable alert data for a contact, localised by the card."""
        conf_key = CONF_SWITCH_1 if contact_num == 1 else CONF_SWITCH_2
        entity_id = self.get_config_or_option(conf_key)
        if not entity_id:
            return None
        st = self.source_value(conf_key)
        if st is None or st in UNAVAILABLE_STATES:
            return {"code": "unavailable", "entity_id": entity_id, "state": st}
        mismatch = self.relay_mismatch_1 if contact_num == 1 else self.relay_mismatch_2
        if mismatch:
            return {"code": "mismatch", "entity_id": entity_id, "state": st}
        return None

    def _display_values(self) -> dict[str, Any]:
        """Secondary values shown by the card, rounded exactly as the card shows them."""
        outdoor = self.source_value(CONF_OUTDOOR_TEMPERATURE)
        if outdoor is None:
            w_temp = self.weather_attr("temperature")
            if w_temp is not None:
                outdoor = str(w_temp)

        # Room humidity has no weather fallback on purpose: the weather entity
        # reports outdoor humidity and the card labels this value "room humidity".
        hum = self.source_value(CONF_HUMIDITY)

        wind = self.source_value(CONF_WIND)
        if wind is None:
            w_wind = self.weather_attr("wind_speed")
            if w_wind is not None:
                wind = str(w_wind)

        precip = self.source_value(CONF_PRECIPITATION)
        if precip is None:
            w_precip = self.weather_attr("precipitation")
            if w_precip is not None:
                precip = str(w_precip)

        return {
            "humidity": round_like_js_round(hum, 0),
            "outdoor_temperature": round_like_js_round(outdoor, 1),
            "wind": round_like_js_to_fixed(wind, 1),
            "precipitation": precip,
            "weather_condition": self.weather_attr("state"),
        }

    def _display_snapshot(self) -> tuple[Any, ...]:
        return tuple(self._display_values().values())

    @property
    def attributes(self) -> dict[str, Any]:
        """Extra attributes consumed by the Lovelace card.

        Only values the card (or state restore) actually reads are exposed, and
        display values are pre-rounded, so the climate state changes only when
        something visible changed. Removed duplicates: room_temperature
        (= current_temperature), target_temperature (= temperature), hysteresis
        (= hysteresis_on), enabled (= hvac mode), eco_timer_remaining (the card
        computes it from eco_timer_until), weather (= weather_condition),
        contact_2_state / switch_2_state and the untranslated contact_N_alert
        texts (the card localises contact_N_alert_code).
        """
        switch_1_id = self.get_config_or_option(CONF_SWITCH_1)
        switch_1_state = self.hass.states.get(switch_1_id) if switch_1_id else None
        if switch_1_id:
            if switch_1_state is not None and switch_1_state.state not in UNAVAILABLE_STATES:
                is_burning = switch_1_state.state == "on"
            else:
                is_burning = False
        else:
            is_burning = self.heating if (self.enabled and self.contact_1_enabled) else False

        display = self._display_values()
        self._display_cache = tuple(display.values())
        alert_1 = self._contact_alert_info(1)
        alert_2 = self._contact_alert_info(2)
        return {
            ATTR_HEATING: is_burning,
            "eco_temperature": self.eco_temperature,
            "effective_target_temperature": self.effective_target_temperature,
            "active_program": self.active_program,
            "room_temperature_fresh": self.room_temperature_fresh,
            "programs": self.programs,
            "card_settings": self.card_settings,
            "eco_timer_until": self.eco_timer_until,
            "relay_timeout": self.relay_timeout,
            "temp_step": self.temp_step,
            "relay_mismatch": (self.relay_mismatch_1 or self.relay_mismatch_2),
            "relay_warning": ("; ".join([w for w in (self.relay_warning if self.relay_mismatch_1 else None, self.relay_warning_2 if self.relay_mismatch_2 else None) if w]) or None),
            "contact_1_enabled": self.contact_1_enabled,
            "contact_2_enabled": self.contact_2_enabled,
            "contact_1_state": is_burning,
            # What the contacts really do now (stage 5 may pause them).
            "contact_1_effective": self.contact_1_enabled and (not self.power_hold or self._power_allow_1),
            "contact_2_effective": self._desired_2() == "on",
            **self._power_attributes(),
            "contact_1_alert_code": (alert_1 or {}).get("code"),
            "contact_1_alert_entity": (alert_1 or {}).get("entity_id"),
            "contact_1_alert_state": (alert_1 or {}).get("state"),
            "contact_2_alert_code": (alert_2 or {}).get("code"),
            "contact_2_alert_entity": (alert_2 or {}).get("entity_id"),
            "contact_2_alert_state": (alert_2 or {}).get("state"),
            "min_target_temperature": self.min_target_temperature,
            "max_target_temperature": self.max_target_temperature,
            "shutdown_contact_1": self.shutdown_contact_1,
            "shutdown_contact_2": self.shutdown_contact_2,
            "hysteresis_on": self.hysteresis_on,
            "hysteresis_off": self.hysteresis_off,
            **display,
            "switch_1": self.get_config_or_option(CONF_SWITCH_1),
            "switch_2": self.get_config_or_option(CONF_SWITCH_2),
        }
