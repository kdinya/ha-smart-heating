"""Physical buttons on the relay win over the card; HA shutdown turns off contact 1 only."""
import pytest
from homeassistant.core import HomeAssistant, State
from pytest_homeassistant_custom_component.common import mock_restore_cache

from test_stage2 import CL, setup  # noqa: F401  (copied next to this file by the README steps)


def _data(hass):
    return [x for x in hass.data["smart_heating"].values() if hasattr(x, "heating")][0]


async def _press(hass, eid, state):
    """Device button: the relay reports a new state that Smart Heating did not send."""
    await hass.async_block_till_done()  # let earlier relay events reach Smart Heating first
    d = _data(hass)
    d._switch_1_cmd_time = 0.0  # outside the echo window of our last command
    hass.states.async_set(eid, state)
    await hass.async_block_till_done()


async def test_button_off_while_heating_stays_off(hass: HomeAssistant):
    mock_restore_cache(hass, [State(CL, "heat", {"temperature": 22.5})])
    e, r = await setup(hass, room="20.0")
    assert hass.states.get("switch.relay1").state == "on"
    r.calls.clear()
    await _press(hass, "switch.relay1", "off")
    a = hass.states.get(CL).attributes
    print("\nBUTTON_OFF", r.calls, a.get("contact_1_enabled"), hass.states.get("switch.relay1").state)
    assert r.calls == []
    assert hass.states.get("switch.relay1").state == "off"
    assert a.get("contact_1_enabled") is False
    # the card's contact 1 button gives control back to the thermostat
    await hass.services.async_call("smart_heating", "set_contact", {"entity_id": CL, "contact_1": True}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get("switch.relay1").state == "on"


async def test_button_on_hands_over_to_thermostat(hass: HomeAssistant):
    # card button off, relay off; room 22.8 is below the off threshold 23.0
    mock_restore_cache(hass, [State(CL, "heat", {"temperature": 22.5, "contact_1_enabled": False})])
    e, r = await setup(hass, room="22.8")
    assert hass.states.get("switch.relay1").state == "off"
    r.calls.clear()
    await _press(hass, "switch.relay1", "on")
    a = hass.states.get(CL).attributes
    print("\nBUTTON_ON", r.calls, a.get("contact_1_enabled"))
    assert r.calls == [] and hass.states.get("switch.relay1").state == "on"
    assert a.get("contact_1_enabled") is True and a.get("contact_1_effective") is True
    # from now on the thermostat decides: warm enough -> off, button stays on
    hass.states.async_set("sensor.room", "23.1"); await hass.async_block_till_done()
    assert hass.states.get("switch.relay1").state == "off"
    assert hass.states.get(CL).attributes.get("contact_1_enabled") is True
    # cold again -> on by itself
    hass.states.async_set("sensor.room", "21.9"); await hass.async_block_till_done()
    assert hass.states.get("switch.relay1").state == "on"
    # pressed on the device while on: off and the card button off
    await _press(hass, "switch.relay1", "off")
    assert hass.states.get("switch.relay1").state == "off"
    assert hass.states.get(CL).attributes.get("contact_1_enabled") is False


async def test_button_on_in_warm_room_follows_thermostat(hass: HomeAssistant):
    mock_restore_cache(hass, [State(CL, "heat", {"temperature": 22.5, "contact_1_enabled": False})])
    e, r = await setup(hass, room="23.5")
    r.calls.clear()
    await _press(hass, "switch.relay1", "on")
    assert ("turn_off", "switch.relay1") in r.calls
    assert hass.states.get(CL).attributes.get("contact_1_enabled") is True


async def test_button_on_with_climate_off(hass: HomeAssistant):
    mock_restore_cache(hass, [State(CL, "off", {"temperature": 22.5})])
    e, r = await setup(hass, room="20.0")
    assert hass.states.get("switch.relay1").state == "off"
    r.calls.clear()
    await _press(hass, "switch.relay1", "on")
    assert r.calls == [] and hass.states.get("switch.relay1").state == "on"
    assert hass.states.get(CL).state == "heat"
    assert hass.states.get(CL).attributes.get("contact_1_enabled") is True
    # card climate off takes over: relay off
    await hass.services.async_call("climate", "set_hvac_mode", {"entity_id": CL, "hvac_mode": "off"}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get("switch.relay1").state == "off"


async def test_own_command_echo_is_not_manual(hass: HomeAssistant):
    mock_restore_cache(hass, [State(CL, "heat", {"temperature": 22.5})])
    e, r = await setup(hass, room="20.0")
    d = _data(hass)
    assert hass.states.get("switch.relay1").state == "on"
    # stale "off" report right after our own "on" command
    hass.states.async_set("switch.relay1", "off"); await hass.async_block_till_done()
    assert d.contact_1_enabled is True and hass.states.get("switch.relay1").state == "on"


async def test_button_contact_2_mirrors(hass: HomeAssistant):
    mock_restore_cache(hass, [State(CL, "heat", {"temperature": 22.5})])
    e, r = await setup(hass, room="20.0")
    r.calls.clear()
    hass.states.async_set("switch.relay2", "on"); await hass.async_block_till_done()
    assert r.calls == [] and hass.states.get(CL).attributes.get("contact_2_enabled") is True
    hass.states.async_set("switch.relay2", "off"); await hass.async_block_till_done()
    assert r.calls == [] and hass.states.get(CL).attributes.get("contact_2_enabled") is False


async def test_shutdown_turns_off_contact_1_keeps_contact_2(hass: HomeAssistant):
    mock_restore_cache(hass, [State(CL, "heat", {"temperature": 22.5})])
    e, r = await setup(hass, room="20.0")
    hass.states.async_set("switch.relay2", "on"); await hass.async_block_till_done()
    assert hass.states.get("switch.relay1").state == "on"
    jobs = [j for j in hass._shutdown_jobs if "smart_heating" in str(j.job.name)]
    assert len(jobs) == 1, hass._shutdown_jobs
    r.calls.clear()
    await hass.async_run_hass_job(jobs[0].job)
    await hass.async_block_till_done()
    print("\nSHUTDOWN", r.calls)
    assert ("turn_off", "switch.relay1") in r.calls
    assert ("turn_off", "switch.relay2") not in r.calls
    assert hass.states.get("switch.relay2").state == "on"
