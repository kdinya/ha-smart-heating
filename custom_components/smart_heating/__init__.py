"""Smart Heating integration."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote

from homeassistant.components.frontend import add_extra_js_url, remove_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import EVENT_HOMEASSISTANT_STARTED, CoreState, HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_call_later

from .const import CONF_SWITCH_1, CONF_SWITCH_2, DOMAIN
from .coordinator import SmartHeatingData

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["climate", "number", "switch"]
CARD_PATH = Path(__file__).parent / "www"
CANONICAL_CARD_URL = "/hacsfiles/ha-smart-heating/smart-heating-card.js"
CARD_VERSION = "1.1.1"
CARD_BUILD = "redesign-v111-11"
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


def _card_url() -> str:
    """Versioned card URL shared by the Lovelace resource and the preload."""
    return f"{CANONICAL_CARD_URL}?v={CARD_VERSION}&build={CARD_BUILD}"


def _loader_url() -> str:
    """Lovelace resource: a tiny inline module that loads the card file and retries.

    While Home Assistant starts, the frontend is served (stage 0) seconds before this
    integration registers the card file (stage 2). A dashboard opened in that window
    gets a 404 for the card and shows "Configuration error" until the page is reloaded
    (home-assistant/frontend#56060). The loader lives in the dashboard resources, so it
    is there from the first second; it retries the card file until it loads, and HA then
    rebuilds the card on its own. Only the first attempt uses the plain URL (shared with
    the boot preload and the browser cache).
    """
    js = (
        "(function l(n){if(customElements.get('smart-heating-card'))return;"
        f"import(location.origin+'{_card_url()}'+(n?'&retry='+n:''))"
        ".catch(function(){if(n<400)setTimeout(function(){l(n+1)},n<20?1000:3000)})})(0)"
    )
    return "data:text/javascript," + quote(js, safe="/:?=&,'()+.;!")


def _is_card_resource_url(url: str) -> bool:
    """Return true for the card file or its loader, regardless of the old prefix."""
    return "/smart-heating-card.js" in unquote(url)


def _get_target_datas(hass: HomeAssistant, call: Any) -> list[SmartHeatingData]:
    """Find SmartHeatingData instances targeted by a service call."""
    entries: dict[str, SmartHeatingData] = {
        k: v for k, v in hass.data.get(DOMAIN, {}).items() if isinstance(v, SmartHeatingData)
    }
    if not entries:
        return []

    raw_entity_id = call.data.get("entity_id")
    if not raw_entity_id:
        return list(entries.values())

    target_eids = [raw_entity_id] if isinstance(raw_entity_id, str) else list(raw_entity_id)
    target_set = set(target_eids)

    matched: list[SmartHeatingData] = []

    # 1. Look up via entity registry if available
    try:
        from homeassistant.helpers import entity_registry as er
        registry = er.async_get(hass)
        for eid in target_set:
            entry = registry.async_get(eid)
            if entry and entry.config_entry_id in entries:
                matched_data = entries[entry.config_entry_id]
                if matched_data not in matched:
                    matched.append(matched_data)
    except Exception:
        pass

    # 2. Look up via known entity IDs tracked on SmartHeatingData
    for data in entries.values():
        if data in matched:
            continue
        known_eids = set(getattr(data, "entity_ids", set()))
        climate_eid = getattr(data, "climate_entity_id", None)
        if climate_eid:
            known_eids.add(climate_eid)
        sw1 = data.get_config_or_option(CONF_SWITCH_1)
        if sw1:
            known_eids.add(sw1)
        sw2 = data.get_config_or_option(CONF_SWITCH_2)
        if sw2:
            known_eids.add(sw2)
        if known_eids & target_set:
            matched.append(data)
        elif data.entry.entry_id in target_set:
            matched.append(data)

    if not matched:
        _LOGGER.warning(
            "Smart Heating service called with entity_id %s, but no matching Smart Heating device was found",
            raw_entity_id,
        )

    return matched

def _register_domain_services(hass: HomeAssistant) -> None:
    """Register domain services once."""
    if hass.services.has_service(DOMAIN, "set_contact"):
        return

    async def async_handle_set_contact(call: Any) -> None:
        contact_1 = call.data.get("contact_1")
        contact_2 = call.data.get("contact_2")
        for data in _get_target_datas(hass, call):
            if contact_1 is not None:
                data.set_contact_1(bool(contact_1))
            if contact_2 is not None:
                data.set_contact_2(bool(contact_2))

    async def async_handle_set_hysteresis(call: Any) -> None:
        h_on = call.data.get("hysteresis_on", call.data.get("hysteresis"))
        h_off = call.data.get("hysteresis_off")
        for data in _get_target_datas(hass, call):
            if h_on is not None:
                data.set_hysteresis_on(float(h_on))
            if h_off is not None:
                data.set_hysteresis_off(float(h_off))

    async def async_handle_set_program(call: Any) -> None:
        has_prog = "program" in call.data
        prog = call.data.get("program")
        has_progs = "programs" in call.data
        progs = call.data.get("programs")
        for data in _get_target_datas(hass, call):
            if has_prog and has_progs:
                data.set_program(prog, progs)
            elif has_prog:
                data.set_program(prog)
            elif has_progs:
                data.set_program(programs=progs)

    async def async_handle_set_eco_timer(call: Any) -> None:
        duration = call.data.get("duration", 0)
        for data in _get_target_datas(hass, call):
            data.set_eco_timer(int(duration))

    async def async_handle_set_relay_timeout(call: Any) -> None:
        timeout = call.data.get("timeout", 10.0)
        for data in _get_target_datas(hass, call):
            data.set_relay_timeout(float(timeout))

    async def async_handle_set_temp_step(call: Any) -> None:
        step = call.data.get("step", 0.5)
        for data in _get_target_datas(hass, call):
            data.set_temp_step(float(step))

    async def async_handle_set_eco_temperature(call: Any) -> None:
        temp = call.data.get("temperature", 18.0)
        for data in _get_target_datas(hass, call):
            data.set_eco_temperature(float(temp))

    async def async_handle_set_min_target_temperature(call: Any) -> None:
        temp = call.data.get("temperature", 16.0)
        for data in _get_target_datas(hass, call):
            data.set_min_target_temperature(float(temp))

    async def async_handle_set_max_target_temperature(call: Any) -> None:
        temp = call.data.get("temperature", 30.0)
        for data in _get_target_datas(hass, call):
            data.set_max_target_temperature(float(temp))

    hass.services.async_register(DOMAIN, "set_contact", async_handle_set_contact)
    hass.services.async_register(DOMAIN, "set_hysteresis", async_handle_set_hysteresis)
    hass.services.async_register(DOMAIN, "set_program", async_handle_set_program)
    hass.services.async_register(DOMAIN, "set_eco_timer", async_handle_set_eco_timer)
    hass.services.async_register(DOMAIN, "set_relay_timeout", async_handle_set_relay_timeout)
    hass.services.async_register(DOMAIN, "set_temp_step", async_handle_set_temp_step)
    hass.services.async_register(DOMAIN, "set_eco_temperature", async_handle_set_eco_temperature)
    hass.services.async_register(DOMAIN, "set_min_target_temperature", async_handle_set_min_target_temperature)
    async def async_handle_set_contact_shutdown(call: Any) -> None:
        contact = int(call.data.get("contact", 1))
        action = str(call.data.get("action", "turn_off"))
        for data in _get_target_datas(hass, call):
            data.set_contact_shutdown(contact, action)

    hass.services.async_register(DOMAIN, "set_max_target_temperature", async_handle_set_max_target_temperature)
    hass.services.async_register(DOMAIN, "set_contact_shutdown", async_handle_set_contact_shutdown)

    async def async_handle_set_power_outage(call: Any) -> None:
        keys = (
            "outage_entity", "power_back_entity", "outage_pre_off_min", "outage_resume_min", "inverter_template",
            "outage_control_enabled", "preheat_enabled", "preheat_lead_min", "preheat_delta",
            "preheat_mode",
        )
        settings = {k: call.data[k] for k in keys if k in call.data}
        for data in _get_target_datas(hass, call):
            data.set_power_outage(**settings)

    hass.services.async_register(DOMAIN, "set_power_outage", async_handle_set_power_outage)

    async def async_handle_set_card_settings(call: Any) -> None:
        settings = call.data.get("settings") or {}
        replace = bool(call.data.get("replace", False))
        for data in _get_target_datas(hass, call):
            data.set_card_settings(settings, replace)

    hass.services.async_register(DOMAIN, "set_card_settings", async_handle_set_card_settings)


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Set up Smart Heating and install its Lovelace card automatically."""
    await hass.http.async_register_static_paths([
        StaticPathConfig("/hacsfiles/ha-smart-heating", str(CARD_PATH), cache_headers=True),
    ])
    # Load the card while the frontend boots, before any dashboard is drawn. As a
    # Lovelace resource alone it arrives late on slow devices and Home Assistant shows
    # "Custom element doesn't exist" until it does. Same URL, so the browser loads it once.
    add_extra_js_url(hass, _card_url())
    async def _register_frontend(_event: Any = None) -> None:
        """Register the card only after Lovelace has initialized."""
        await async_register_lovelace_resource(hass)

    _register_domain_services(hass)

    if hass.state is CoreState.running:
        hass.async_create_task(_register_frontend())
    else:
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _register_frontend)
    return True


async def async_register_lovelace_resource(hass: HomeAssistant) -> None:
    """Create or update the card in Lovelace storage resources."""
    lovelace = hass.data.get("lovelace")
    resources = getattr(lovelace, "resources", None) if lovelace else None
    mode = getattr(lovelace, "mode", getattr(lovelace, "resource_mode", "yaml")) if lovelace else "yaml"

    if resources is None or mode != "storage":
        # YAML dashboards do not have a writable Lovelace resource store.
        _LOGGER.debug("Lovelace is not in storage mode; add the canonical HACS resource in YAML")
        return

    if not resources.loaded:
        if hasattr(resources, "async_load"):
            try:
                await resources.async_load()
            except Exception as err:
                _LOGGER.debug("Could not eager load Lovelace resources: %s", err)
        if not resources.loaded:
            async_call_later(
                hass,
                5,
                lambda _now: hass.async_create_task(
                    async_register_lovelace_resource(hass)
                ),
            )
            return

    card_resources = [
        resource for resource in resources.async_items()
        if _is_card_resource_url(resource["url"])
    ]
    existing = card_resources[0] if card_resources else None
    url = _loader_url()
    if existing is None:
        await resources.async_create_item({"res_type": "module", "url": url})
        _LOGGER.info("Registered Smart Heating Lovelace card resource: %s", url)
    elif existing["url"] != url:
        await resources.async_update_item(
            existing["id"], {"res_type": "module", "url": url}
        )
        _LOGGER.info("Updated Smart Heating Lovelace card resource to %s", url)

    for resource in card_resources[1:]:
        await resources.async_delete_item(resource["id"])
        _LOGGER.info("Removed duplicate Smart Heating Lovelace card resource: %s", resource["url"])


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Smart Heating from a config entry."""
    data = SmartHeatingData(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = data
    _register_domain_services(hass)
    await data.async_start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Fallback if the climate entity is disabled and never restores a state.
    data.mark_restored()
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))


    return True


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Apply changed options by reloading the entry."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        data = hass.data[DOMAIN].pop(entry.entry_id)
        await data.async_stop()
    return unloaded


async def _async_backup_removed_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Keep the removed entry's settings so re-adding it with the same name restores them."""
    data = SmartHeatingData(hass, entry)
    await data.async_backup_for_reinstall()


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove the shared Lovelace card resource after the last entry."""
    try:
        await _async_backup_removed_entry(hass, entry)
    except Exception as err:
        _LOGGER.warning("Could not back up Smart Heating settings: %s", err)
    remaining = [
        item for item in hass.config_entries.async_entries(DOMAIN)
        if item.entry_id != entry.entry_id
    ]
    if remaining:
        return

    try:
        remove_extra_js_url(hass, _card_url())
    except KeyError:
        pass
    lovelace = hass.data.get("lovelace")
    resources = getattr(lovelace, "resources", None) if lovelace else None
    if resources is not None and resources.loaded:
        for resource in list(resources.async_items()):
            if _is_card_resource_url(resource["url"]):
                await resources.async_delete_item(resource["id"])
