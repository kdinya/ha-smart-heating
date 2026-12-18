"""Climate platform for Smart Heating."""
from __future__ import annotations

import logging

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.helpers.restore_state import RestoreEntity

from .const import (
    CONF_HYSTERESIS,
    DOMAIN,
)
from .coordinator import SmartHeatingData

_LOGGER = logging.getLogger(__name__)

# Home Assistant 2026.12+ uses native_* temperature properties; the old names
# stop working in 2027.11. Older versions only know the old names.
_NATIVE_TEMPERATURES = hasattr(ClimateEntity, "native_current_temperature")


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up the single climate entity of a Smart Heating device."""
    async_add_entities([SmartHeatingClimate(hass.data[DOMAIN][entry.entry_id], entry)])


class SmartHeatingClimate(RestoreEntity, ClimateEntity):
    """Hysteresis thermostat exposed as a climate entity."""

    _attr_has_entity_name = True
    if _NATIVE_TEMPERATURES:
        _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    else:
        _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT, HVACMode.OFF]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )
    # Configuration-like attributes stay in the live state (the card reads
    # them) but are not written to the recorder database on every change.
    # Values used by the card's daily statistics (current_temperature,
    # temperature, heating, hvac_action, effective_target_temperature) and the
    # weather values remain recorded.
    _unrecorded_attributes = frozenset(
        {
            "programs",
            "room_temperature_fresh",
            "card_settings",
            "eco_temperature",
            "eco_timer_until",
            "relay_timeout",
            "relay_warning",
            "temp_step",
            "min_target_temperature",
            "max_target_temperature",
            "shutdown_contact_1",
            "shutdown_contact_2",
            "contact_1_effective",
            "contact_2_effective",
            "power_resume_at",
            "power_outage_at",
            "power_template_error",
            "power_wait_data",
            "outage_entity",
            "power_back_entity",
            "power_next_outage",
            "power_back_at",
            "outage_pre_off_min",
            "outage_resume_min",
            "inverter_template",
            "outage_control_enabled",
            "preheat_enabled",
            "preheat_lead_min",
            "preheat_delta",
            "preheat_mode",
            "power_preheat_at",
            "hysteresis_on",
            "hysteresis_off",
            "contact_1_alert_entity",
            "contact_1_alert_state",
            "contact_2_alert_entity",
            "contact_2_alert_state",
            "switch_1",
            "switch_2",
        }
    )
    @property
    def min_temp(self) -> float:
        return self.data.min_target_temperature

    @property
    def max_temp(self) -> float:
        return self.data.max_target_temperature

    @property
    def target_temperature_step(self) -> float:
        return self.data.temp_step

    def __init__(self, data: SmartHeatingData, entry) -> None:
        self.data = data
        self._attr_unique_id = f"{entry.entry_id}_climate"
        self._attr_name = "Газовий котел"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": data.name,
            "manufacturer": "Smart Heating",
            "model": "Hysteresis boiler controller",
        }
        self._remove_listener = None

    async def async_added_to_hass(self) -> None:
        """Restore the previous mode, target temperature and hysteresis.

        Only an explicit `heat` re-enables the control. A restored `unknown` or
        `unavailable` state (e.g. after a crash) must not be treated as `heat`.
        """
        await super().async_added_to_hass()
        self.data.climate_entity_id = self.entity_id
        if hasattr(self.data, 'entity_ids'):
            self.data.entity_ids.add(self.entity_id)
        last_state = await self.async_get_last_state()
        if last_state:
            self.data.enabled = last_state.state == HVACMode.HEAT
            attributes = last_state.attributes
            min_t = attributes.get("min_target_temperature", attributes.get("min_temp"))
            if min_t is not None:
                try:
                    self.data.set_min_target_temperature(float(min_t))
                except (TypeError, ValueError):
                    _LOGGER.debug("Ignoring restored min target temperature %r", min_t)
            max_t = attributes.get("max_target_temperature", attributes.get("max_temp"))
            if max_t is not None:
                try:
                    self.data.set_max_target_temperature(float(max_t))
                except (TypeError, ValueError):
                    _LOGGER.debug("Ignoring restored max target temperature %r", max_t)
            target = attributes.get(ATTR_TEMPERATURE, attributes.get("target_temperature"))
            if target is not None:
                try:
                    self.data.set_target(float(target))
                except (TypeError, ValueError):
                    _LOGGER.debug("Ignoring restored target temperature %r", target)
            h_on = attributes.get("hysteresis_on", attributes.get(CONF_HYSTERESIS))
            if h_on is not None:
                try:
                    self.data.set_hysteresis_on(float(h_on))
                except (TypeError, ValueError):
                    _LOGGER.debug("Ignoring restored turn-on delta %r", h_on)
            h_off = attributes.get("hysteresis_off")
            if h_off is not None:
                try:
                    self.data.set_hysteresis_off(float(h_off))
                except (TypeError, ValueError):
                    _LOGGER.debug("Ignoring restored turn-off delta %r", h_off)
            c1 = attributes.get("contact_1_enabled")
            if c1 is not None:
                self.data.contact_1_enabled = bool(c1)
            c2 = attributes.get("contact_2_enabled")
            if c2 is not None:
                self.data.contact_2_enabled = bool(c2)
        self._remove_listener = self.data.async_add_listener(self.async_write_ha_state)
        # Stage 2.0: relays are driven only from here on, with the restored mode.
        self.data.mark_restored()

    async def async_will_remove_from_hass(self) -> None:
        """Drop the state listener."""
        if getattr(self.data, 'climate_entity_id', None) == self.entity_id:
            self.data.climate_entity_id = None
        if hasattr(self.data, 'entity_ids'):
            self.data.entity_ids.discard(self.entity_id)
        if self._remove_listener:
            self._remove_listener()
            self._remove_listener = None

    if _NATIVE_TEMPERATURES:

        @property
        def native_current_temperature(self) -> float | None:
            return self.data.room_temperature

        @property
        def native_target_temperature(self) -> float:
            return self.data.target_temperature

    else:

        @property
        def current_temperature(self) -> float | None:
            return self.data.room_temperature

        @property
        def target_temperature(self) -> float:
            return self.data.target_temperature

    @property
    def hvac_mode(self) -> HVACMode:
        return HVACMode.HEAT if self.data.enabled else HVACMode.OFF

    @property
    def hvac_action(self) -> HVACAction:
        """Report whether the boiler is actually firing right now."""
        if not self.data.enabled:
            return HVACAction.OFF
        return HVACAction.HEATING if (self.data.contact_1_enabled and self.data.heating) else HVACAction.IDLE

    @property
    def extra_state_attributes(self) -> dict:
        return self.data.attributes

    async def async_set_temperature(self, **kwargs) -> None:
        """Set a new target temperature."""
        if ATTR_TEMPERATURE in kwargs:
            # The setter notifies listeners, which writes this entity's state.
            self.data.set_target(float(kwargs[ATTR_TEMPERATURE]))

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Enable or disable the hysteresis control."""
        if hvac_mode not in self._attr_hvac_modes:
            return
        # The setter notifies listeners, which writes this entity's state.
        self.data.set_enabled(hvac_mode == HVACMode.HEAT)

    async def async_turn_on(self) -> None:
        await self.async_set_hvac_mode(HVACMode.HEAT)

    async def async_turn_off(self) -> None:
        await self.async_set_hvac_mode(HVACMode.OFF)
