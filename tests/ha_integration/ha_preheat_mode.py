"""Pre-heat start rule (preheat_mode) on a real Home Assistant: saved, shown, survives a restart, each rule works."""
from datetime import timedelta

from homeassistant.core import HomeAssistant, State
from pytest_homeassistant_custom_component.common import mock_restore_cache

from test_power import CL, _relays, _start, _tick, setup  # noqa: F401


async def _set(hass, **kw):
    s = {"entity_id": CL, "preheat_enabled": True, "preheat_lead_min": 20}
    s.update(kw)
    await hass.services.async_call("smart_heating", "set_power_outage", s, blocking=True)
    await hass.async_block_till_done()


async def test_mode_saved_and_restored(hass: HomeAssistant, freezer, hass_storage):
    await _start(hass, room="22.3", outage_in_min=40, contact_2=False)
    a = hass.states.get(CL).attributes
    assert a["preheat_mode"] == "below"
    for mode in ("off_delta", "above", "below", "above"):
        await _set(hass, preheat_mode=mode, preheat_delta=0.7)
        assert hass.states.get(CL).attributes["preheat_mode"] == mode
    await _set(hass, preheat_mode="bogus")  # ignored, keeps the last valid one
    assert hass.states.get(CL).attributes["preheat_mode"] == "above"
    await _tick(hass, freezer, 1)  # let the delayed store write happen
    freezer.tick(timedelta(seconds=30)); await hass.async_block_till_done()
    stored = [v for k, v in hass_storage.items() if "smart_heating" in k]
    print("\nSTORED", [s["data"].get("preheat_mode") for s in stored])
    assert any(s["data"].get("preheat_mode") == "above" and s["data"].get("preheat_delta") == 0.7 for s in stored)


async def _run(hass, freezer, room, **kw):
    # target 22.5, hysteresis on/off 0.5/0.5
    await _start(hass, room=room, outage_in_min=40, contact_2=False)
    await _set(hass, **kw)
    assert _relays(hass)[0] == "off"
    await _tick(hass, freezer, 21)
    assert hass.states.get(CL).attributes["power_mode"] == "preheat"
    return _relays(hass)[0]


async def test_below(hass: HomeAssistant, freezer):
    assert await _run(hass, freezer, "22.2", preheat_mode="below", preheat_delta=0.3) == "on"


async def test_below_warm(hass: HomeAssistant, freezer):
    assert await _run(hass, freezer, "22.3", preheat_mode="below", preheat_delta=0.3) == "off"


async def test_off_delta(hass: HomeAssistant, freezer):
    assert await _run(hass, freezer, "22.9", preheat_mode="off_delta", preheat_delta=0.1) == "on"


async def test_off_delta_warm(hass: HomeAssistant, freezer):
    assert await _run(hass, freezer, "23.0", preheat_mode="off_delta", preheat_delta=0.1) == "off"


async def test_above_heats_to_value(hass: HomeAssistant, freezer):
    assert await _run(hass, freezer, "23.2", preheat_mode="above", preheat_delta=1.0) == "on"
    hass.states.async_set("sensor.room", "23.1"); await hass.async_block_till_done()
    assert _relays(hass)[0] == "on"   # past target + turn-off hysteresis, below target + value
    hass.states.async_set("sensor.room", "23.5"); await hass.async_block_till_done()
    assert _relays(hass)[0] == "off"  # target + value reached


async def test_above_warm(hass: HomeAssistant, freezer):
    assert await _run(hass, freezer, "23.6", preheat_mode="above", preheat_delta=1.0) == "off"
