from datetime import timedelta
import pytest
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry, async_fire_time_changed, mock_restore_cache)

CL = "climate.smart_heating_gazovii_kotel"

def data(**kw):
    d = {"name": "Smart Heating", "room_temperature": "sensor.room", "switch_1": "switch.relay1",
         "switch_2": "switch.relay2", "target_temperature": 22.5}
    d.update(kw); return d

class Relays:
    def __init__(self, hass, follow=True):
        self.calls = []; self.hass = hass; self.follow = follow
    async def turn(self, call):
        eid = call.data["entity_id"]; eid = eid[0] if isinstance(eid, list) else eid
        self.calls.append((call.service, eid))
        if self.follow:
            self.hass.states.async_set(eid, "on" if call.service == "turn_on" else "off")
    def register(self):
        self.hass.services.async_register("switch", "turn_on", self.turn)
        self.hass.services.async_register("switch", "turn_off", self.turn)

async def setup(hass, room="20.0", follow=True, **kw):
    from homeassistant.setup import async_setup_component
    # Load the real switch domain first so it cannot replace the fake relay services mid-setup.
    for dom in ("switch", "climate", "number"):
        assert await async_setup_component(hass, dom, {})
    r = Relays(hass, follow); r.register()
    hass.states.async_set("sensor.room", room)
    hass.states.async_set("switch.relay1", "off"); hass.states.async_set("switch.relay2", "off")
    for k, v in kw.pop("states", {}).items(): hass.states.async_set(k, v[0], v[1] if len(v) > 1 else None)
    e = MockConfigEntry(domain="smart_heating", data=data(**kw), title="Smart Heating"); e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id); await hass.async_block_till_done()
    r.register(); await hass.async_block_till_done()
    return e, r

async def test_restart_with_heating_off_never_turns_relay_on(hass: HomeAssistant):
    mock_restore_cache(hass, [State(CL, "off", {"temperature": 22.5})])
    e, r = await setup(hass, room="20.0")
    print("\nCALLS_OFF", r.calls, hass.states.get(CL).state)
    assert ("turn_on", "switch.relay1") not in r.calls
    assert hass.states.get(CL).state == "off"

async def test_restart_with_heating_on_resumes(hass: HomeAssistant):
    mock_restore_cache(hass, [State(CL, "heat", {"temperature": 22.5})])
    e, r = await setup(hass, room="20.0")
    d = [x for x in hass.data["smart_heating"].values() if hasattr(x, "heating")][0]
    print("\nCALLS_HEAT", r.calls, hass.states.get("switch.relay1").state, d.heating, d.enabled, hass.states.get(CL).state)
    assert hass.states.get("switch.relay1").state == "on"

async def test_weather_attribute_only_change_updates(hass: HomeAssistant):
    e, r = await setup(hass, room="23.0", weather="weather.home",
                       states={"weather.home": ("sunny", {"temperature": 5.1, "wind_speed": 2.4})})
    before = hass.states.get(CL).attributes.get("outdoor_temperature")
    hass.states.async_set("weather.home", "sunny", {"temperature": 5.4, "wind_speed": 3.1})
    await hass.async_block_till_done()
    a = hass.states.get(CL).attributes
    print("\nWEATHER", before, "->", a.get("outdoor_temperature"), a.get("wind"))
    assert a.get("outdoor_temperature") == "5.4"

async def test_eco_timer_ends_on_time(hass: HomeAssistant, freezer):
    e, r = await setup(hass, room="22.6")   # above target-0.5 -> idle; eco(<) idle too
    await hass.services.async_call("smart_heating", "set_eco_timer", {"entity_id": CL, "duration": 1}, blocking=True)
    await hass.async_block_till_done()
    eco = hass.states.get(CL).attributes.get("effective_target_temperature")
    freezer.tick(timedelta(seconds=61)); async_fire_time_changed(hass); await hass.async_block_till_done()
    after = hass.states.get(CL).attributes.get("effective_target_temperature")
    print("\nECO", eco, "->", after)
    assert after == 22.5 and eco != 22.5

async def test_hour_change_switches_program(hass: HomeAssistant, freezer):
    now = dt_util.now().replace(minute=59, second=50, microsecond=0)
    freezer.move_to(now)
    e, r = await setup(hass, room="21.5")   # target 22.5 heats (<=22.0); eco default lower -> idle
    h = now.hour; nxt = (h + 1) % 24
    hours = [0] * 24; hours[nxt] = 1
    await hass.services.async_call("smart_heating", "set_program", {"entity_id": CL, "programs": {"P1": {"name": "P1", "hours": hours}}, "program": "P1"}, blocking=True)
    await hass.async_block_till_done()
    before = hass.states.get("switch.relay1").state
    freezer.tick(timedelta(seconds=11)); async_fire_time_changed(hass); await hass.async_block_till_done()
    after = hass.states.get("switch.relay1").state
    print("\nHOUR", before, "->", after, hass.states.get(CL).attributes.get("effective_target_temperature"))
    assert before == "off" and after == "on"

async def test_relay_timeout_without_new_events(hass: HomeAssistant, freezer):
    mock_restore_cache(hass, [State(CL, "heat", {"temperature": 22.5})])
    e, r = await setup(hass, room="20.0", follow=False)
    code0 = hass.states.get(CL).attributes.get("contact_1_alert_code")
    freezer.tick(timedelta(seconds=12)); async_fire_time_changed(hass); await hass.async_block_till_done()
    a = hass.states.get(CL).attributes
    print("\nRELAY", code0, "->", a.get("contact_1_alert_code"), r.calls)
    assert a.get("contact_1_alert_code") == "mismatch"

async def test_switch2_change_mirrors_without_evaluate(hass: HomeAssistant):
    e, r = await setup(hass, room="23.0")
    d = hass.data["smart_heating"][e.entry_id]
    n = {"eval": 0}; orig = d.evaluate
    def counted(*a, **k): n["eval"] += 1; return orig(*a, **k)
    d.evaluate = counted
    hass.states.async_set("switch.relay2", "on"); await hass.async_block_till_done()
    print("\nSW2", d.contact_2_enabled, n)
    assert d.contact_2_enabled is True and n["eval"] == 0

async def test_two_devices(hass: HomeAssistant, freezer):
    r = Relays(hass); r.register()
    for i in (1, 2):
        hass.states.async_set(f"sensor.room{i}", "20.0"); hass.states.async_set(f"switch.r{i}", "off")
        e = MockConfigEntry(domain="smart_heating", title=f"H{i}",
            data={"name": f"H{i}", "room_temperature": f"sensor.room{i}", "switch_1": f"switch.r{i}", "target_temperature": 22.5})
        e.add_to_hass(hass); assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done(); r.register()
    freezer.tick(timedelta(seconds=3))  # past the 2 s resend cooldown of the setup-time calls
    hass.states.async_set("sensor.room1", "20.1"); hass.states.async_set("sensor.room2", "20.1"); await hass.async_block_till_done()
    print("\nTWO", hass.states.get("switch.r1").state, hass.states.get("switch.r2").state, r.calls, [ (d.name, d.heating, d._restored) for d in hass.data["smart_heating"].values() if hasattr(d,"heating")])
    assert hass.states.get("switch.r1").state == "on" and hass.states.get("switch.r2").state == "on"

async def test_settings_survive_restart(hass: HomeAssistant, hass_storage):
    e, r = await setup(hass, room="23.0")
    d = hass.data["smart_heating"][e.entry_id]
    d.set_eco_temperature(17.0); d.set_relay_timeout(25); d.set_temp_step(0.1); d.set_hysteresis_off(0.3)
    await d._store.async_save(d._store_data())
    assert await hass.config_entries.async_reload(e.entry_id); await hass.async_block_till_done()
    d2 = hass.data["smart_heating"][e.entry_id]
    print("\nPERSIST", d2.eco_temperature, d2.relay_timeout, d2.temp_step, d2.hysteresis_off)
    assert (d2.eco_temperature, d2.relay_timeout, d2.temp_step, d2.hysteresis_off) == (17.0, 25.0, 0.1, 0.3)
