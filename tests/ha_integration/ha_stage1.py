import json
from collections import Counter
from homeassistant.core import HomeAssistant, callback
from homeassistant.const import EVENT_STATE_CHANGED
from pytest_homeassistant_custom_component.common import MockConfigEntry

DATA = {"name": "Smart Heating", "room_temperature": "sensor.room", "switch_1": "switch.relay1",
        "switch_2": "switch.relay2", "humidity": "sensor.hum", "outdoor_temperature": "sensor.out",
        "wind": "sensor.wind", "target_temperature": 22.5}

async def _setup(hass):
    calls = []
    async def turn(call):
        calls.append((call.service, call.data["entity_id"]))
        eid = call.data["entity_id"]; eid = eid[0] if isinstance(eid, list) else eid
        hass.states.async_set(eid, "on" if call.service == "turn_on" else "off")
    hass.services.async_register("switch", "turn_on", turn)
    hass.services.async_register("switch", "turn_off", turn)
    hass.states.async_set("sensor.room", "22.48")
    hass.states.async_set("sensor.hum", "40.04")
    hass.states.async_set("sensor.out", "-0.83")
    hass.states.async_set("sensor.wind", "1.75")
    hass.states.async_set("switch.relay1", "off")
    hass.states.async_set("switch.relay2", "off")
    entry = MockConfigEntry(domain="smart_heating", data=DATA, title="Smart Heating")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    hass.services.async_register("switch", "turn_on", turn)   # override the real switch component's service
    hass.services.async_register("switch", "turn_off", turn)
    return entry, calls

async def test_writes(hass: HomeAssistant):
    entry, calls = await _setup(hass)
    ours = {e for e in hass.states.async_entity_ids() if "smart_heating" in e}
    climate = next(e for e in ours if e.startswith("climate."))
    a = hass.states.get(climate).attributes
    print("\nENTITIES", sorted(ours))
    print("ATTR_COUNT", len(a), "SIZE", len(json.dumps(dict(a), default=str)))
    print("ATTRS", json.dumps({k: a[k] for k in ("humidity","outdoor_temperature","wind","current_temperature") if k in a}))
    ev = Counter()
    @callback
    def on(event):
        if event.data["entity_id"] in ours: ev[event.data["entity_id"].split(".")[0]] += 1
    hass.bus.async_listen(EVENT_STATE_CHANGED, on)

    def step(name):
        print(f"STEP {name:38s}", dict(ev)); ev.clear()

    for v in ("40.11", "40.22", "40.31", "39.9"): hass.states.async_set("sensor.hum", v); await hass.async_block_till_done()
    step("humidity drift 40.04..39.9 (x4)")
    for v in ("1.76", "1.77", "1.78"): hass.states.async_set("sensor.wind", v); await hass.async_block_till_done()
    step("wind drift 1.76..1.78 (x3)")
    for v in ("22.47", "22.46", "22.51"): hass.states.async_set("sensor.room", v); await hass.async_block_till_done()
    step("room drift 22.47..22.51 (x3)")
    hass.states.async_set("sensor.hum", "42.0"); await hass.async_block_till_done()
    step("humidity real change 42")
    await hass.services.async_call("climate", "set_temperature", {"entity_id": climate, "temperature": 23.0}, blocking=True)
    await hass.async_block_till_done()
    step("set target 23.0")
    hass.states.async_set("sensor.room", "22.0"); await hass.async_block_till_done()
    await hass.async_block_till_done()
    step("room 22.0 -> heating on")
    hass.states.async_set("sensor.room", "20.0"); await hass.async_block_till_done(); await hass.async_block_till_done()
    step("room 20.0 -> heating on")
    d = hass.data["smart_heating"][entry.entry_id]
    print("DBG", hass.states.get(climate).state, d.enabled, d.contact_1_enabled, d.heating, d.room_temperature, d.effective_target_temperature, d.hysteresis_on, d._shutdown_executed)
    print("SWITCH_CALLS", calls)
    print("FINAL", hass.states.get(climate).attributes.get("heating"), hass.states.get("switch.relay1").state)
    ent = hass.data["entity_components"]["climate"].get_entity(climate) if "entity_components" in hass.data else None
    print("UNRECORDED", sorted(getattr(ent, "_unrecorded_attributes", []))[:3] if ent else "n/a")
    await hass.services.async_call("climate", "set_hvac_mode", {"entity_id": climate, "hvac_mode": "off"}, blocking=True)
    await hass.async_block_till_done()
    step("hvac off")
    print("RELAY1", hass.states.get("switch.relay1").state, hass.states.get(climate).state)
