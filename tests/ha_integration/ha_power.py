"""Stage 5: power outage schedule and inverter."""
from datetime import timedelta

from homeassistant.core import HomeAssistant, State
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed, mock_restore_cache

from test_stage2 import CL, setup  # noqa: F401  (copied next to this file by the README steps)

NEXT = "sensor.next_outage"
BACK = "sensor.power_back"
VOLT = "sensor.voltage"
TPL = "{{ states('sensor.voltage') | float(0) > 230 }}"


def _data(hass):
    return [x for x in hass.data["smart_heating"].values() if hasattr(x, "heating")][0]


def _relays(hass):
    return hass.states.get("switch.relay1").state, hass.states.get("switch.relay2").state


async def _tick(hass, freezer, minutes):
    freezer.tick(timedelta(minutes=minutes))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def _start(hass, room="20.0", outage_in_min=30, template=False, contact_2=True, freezer=None):
    mock_restore_cache(hass, [State(CL, "heat", {"temperature": 22.5})])
    at = dt_util.utcnow() + timedelta(minutes=outage_in_min)
    e, r = await setup(hass, room=room, states={NEXT: (at.isoformat(),), BACK: ((at + timedelta(hours=4)).isoformat(),), VOLT: ("220",)})
    if contact_2:
        await hass.services.async_call("smart_heating", "set_contact", {"entity_id": CL, "contact_2": True}, blocking=True)
    settings = {"entity_id": CL, "outage_entity": NEXT, "power_back_entity": BACK,
                "outage_pre_off_min": 10, "outage_resume_min": 15}
    if template:
        settings["inverter_template"] = TPL
    await hass.services.async_call("smart_heating", "set_power_outage", settings, blocking=True)
    await hass.async_block_till_done()
    if template:
        # The value present when the template is set may be stale: a new one is needed.
        assert _data(hass).power_wait_data is True
        hass.states.async_set(VOLT, "221"); await hass.async_block_till_done()
        assert _data(hass).power_wait_data is False
        # a command already on its way is corrected by the relay check (relay timeout)
        freezer.tick(timedelta(seconds=62)); async_fire_time_changed(hass); await hass.async_block_till_done()
    return e, r, at


async def test_off_before_outage_then_back(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass, template=True, freezer=freezer)
    assert _relays(hass) == ("on", "on")
    await _tick(hass, freezer, 21)  # 9 min before the outage
    a = hass.states.get(CL).attributes
    print("\nPRE", _relays(hass), a["power_mode"], a["power_resume_at"])
    assert a["power_mode"] == "pre_outage" and _relays(hass) == ("off", "off")
    assert a["contact_2_enabled"] is True and a["contact_2_effective"] is False  # setting kept
    # the outage happens; the sensor moves on to the next outage
    hass.states.async_set(VOLT, "235"); hass.states.async_set(NEXT, (at + timedelta(hours=8)).isoformat())
    await _tick(hass, freezer, 12)
    assert hass.states.get(CL).attributes["power_mode"] == "inverter" and _relays(hass) == ("off", "off")
    await _tick(hass, freezer, 60)
    hass.states.async_set(VOLT, "220"); await hass.async_block_till_done()
    print("BACK", _relays(hass), hass.states.get(CL).attributes["power_mode"])
    assert hass.states.get(CL).attributes["power_mode"] == "normal" and _relays(hass) == ("on", "on")


async def test_outage_did_not_happen_resumes(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass)
    await _tick(hass, freezer, 25)
    assert _relays(hass) == ("off", "off")
    await _tick(hass, freezer, 15)  # 10 min after the planned time: still paused
    assert hass.states.get(CL).attributes["power_mode"] == "pre_outage"
    await _tick(hass, freezer, 6)  # 16 min after: resume
    print("\nNO_OUTAGE", _relays(hass), hass.states.get(CL).attributes["power_mode"])
    assert hass.states.get(CL).attributes["power_mode"] == "normal" and _relays(hass) == ("on", "on")


async def test_schedule_change_reschedules(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass)
    hass.states.async_set(NEXT, (at + timedelta(hours=1)).isoformat()); await hass.async_block_till_done()
    await _tick(hass, freezer, 21)  # the old time would pause here
    assert hass.states.get(CL).attributes["power_mode"] == "normal" and _relays(hass) == ("on", "on")
    await _tick(hass, freezer, 60)  # 81 min: 9 min before the new outage
    print("\nRESCHEDULE", hass.states.get(CL).attributes["power_outage_at"], _relays(hass))
    assert hass.states.get(CL).attributes["power_mode"] == "pre_outage" and _relays(hass) == ("off", "off")


async def test_outage_cancelled(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass)
    hass.states.async_set(NEXT, "unknown"); await hass.async_block_till_done()
    await _tick(hass, freezer, 25)
    assert hass.states.get(CL).attributes["power_mode"] == "normal" and _relays(hass) == ("on", "on")


async def test_inverter_true_false_and_manual(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass, outage_in_min=600, template=True, freezer=freezer)
    assert _relays(hass) == ("on", "on")
    hass.states.async_set(VOLT, "235"); await hass.async_block_till_done()
    a = hass.states.get(CL).attributes
    assert a["power_mode"] == "inverter" and _relays(hass) == ("off", "off")
    # voltage changes but the result does not: nothing happens
    r.calls.clear()
    hass.states.async_set(VOLT, "236"); await hass.async_block_till_done()
    assert r.calls == []
    # by hand from the card: allowed
    await hass.services.async_call("smart_heating", "set_contact", {"entity_id": CL, "contact_1": True, "contact_2": True}, blocking=True)
    await hass.async_block_till_done()
    print("\nINVERTER_MANUAL", _relays(hass))
    assert _relays(hass) == ("on", "on")
    # template error keeps the previous state
    await hass.services.async_call("smart_heating", "set_power_outage",
                                   {"entity_id": CL, "inverter_template": "{{ states('sensor.voltage') | float > 230 }}"}, blocking=True)
    d = _data(hass)
    d._inverter_on = True; d._update_power_mode()
    hass.states.async_set(VOLT, "unavailable"); await hass.async_block_till_done()
    a = hass.states.get(CL).attributes
    print("TPL_ERR", a["power_mode"], a["power_template_error"])
    assert a["power_mode"] == "inverter" and a["power_template_error"]
    # back from unavailable with the same value as before: may be a cached one, keep the pause
    hass.states.async_set(VOLT, "236"); await hass.async_block_till_done()
    a = hass.states.get(CL).attributes
    assert a["power_mode"] == "inverter" and a["power_wait_data"] is True
    # grid back (a fresh value)
    hass.states.async_set(VOLT, "219"); await hass.async_block_till_done()
    a = hass.states.get(CL).attributes
    assert a["power_mode"] == "normal" and a["power_template_error"] is None and _relays(hass) == ("on", "on")


async def test_schedule_says_outage_but_grid_is_there(hass: HomeAssistant, freezer):
    # The template decides: the schedule says outage but the voltage is the
    # grid's, so work resumes after outage_resume_min (live HA, 2026-12-14).
    e, r, at = await _start(hass, template=True, freezer=freezer)
    await _tick(hass, freezer, 25)
    assert hass.states.get(CL).attributes["power_mode"] == "pre_outage"
    await _tick(hass, freezer, 21)
    assert hass.states.get(CL).attributes["power_mode"] == "normal" and _relays(hass) == ("on", "on")


async def test_device_button_during_pause(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass)
    await _tick(hass, freezer, 25)
    assert _relays(hass) == ("off", "off")
    d = _data(hass); d._switch_1_cmd_time = 0.0
    hass.states.async_set("switch.relay2", "on"); await hass.async_block_till_done()
    hass.states.async_set("switch.relay1", "on"); await hass.async_block_till_done()
    assert _relays(hass) == ("on", "on")
    a = hass.states.get(CL).attributes
    assert a["contact_1_effective"] is True and a["contact_1_enabled"] is True
    # pressed again: off, and the card's contact 1 button shows off
    d._switch_1_cmd_time = 0.0
    hass.states.async_set("switch.relay1", "off"); await hass.async_block_till_done()
    a = hass.states.get(CL).attributes
    assert _relays(hass)[0] == "off" and a["contact_1_enabled"] is False and a["contact_1_effective"] is False


async def test_card_times_attributes(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass, template=True, freezer=freezer)
    a = hass.states.get(CL).attributes
    assert dt_util.parse_datetime(a["power_next_outage"]) == at.replace(microsecond=at.microsecond)
    assert dt_util.parse_datetime(a["power_back_at"]) == at + timedelta(hours=4)
    assert a["power_back_entity"] == BACK and "outage_now_entity" not in a
    # the power back time moves: the card gets the new time at once
    hass.states.async_set(BACK, (at + timedelta(hours=5)).isoformat()); await hass.async_block_till_done()
    assert dt_util.parse_datetime(hass.states.get(CL).attributes["power_back_at"]) == at + timedelta(hours=5)


async def test_restart_mid_window_keeps_pause_and_manual(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass, outage_in_min=600, template=True, freezer=freezer)
    hass.states.async_set(VOLT, "235"); await hass.async_block_till_done()
    await hass.services.async_call("smart_heating", "set_contact", {"entity_id": CL, "contact_1": True}, blocking=True)
    await hass.async_block_till_done()
    assert _relays(hass)[0] == "on"
    await hass.config_entries.async_reload(e.entry_id); await hass.async_block_till_done()
    r.register()
    hass.states.async_set("switch.relay1", "on"); await hass.async_block_till_done()
    d = _data(hass)
    print("\nRESTART", d.power_mode, d._power_allow_1, _relays(hass))
    assert d.power_mode == "inverter" and d._power_allow_1 is True
    assert _relays(hass)[0] == "on" and _relays(hass)[1] == "off"


async def test_restart_inside_pre_outage(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass)
    await _tick(hass, freezer, 25)
    await hass.config_entries.async_reload(e.entry_id); await hass.async_block_till_done()
    r.register(); await hass.async_block_till_done()
    assert _data(hass).power_mode == "pre_outage" and _relays(hass) == ("off", "off")
    await _tick(hass, freezer, 21)
    assert _data(hass).power_mode == "normal" and _relays(hass) == ("on", "on")


async def test_no_settings_no_change(hass: HomeAssistant):
    mock_restore_cache(hass, [State(CL, "heat", {"temperature": 22.5})])
    e, r = await setup(hass, room="20.0")
    a = hass.states.get(CL).attributes
    assert a["power_mode"] == "normal" and hass.states.get("switch.relay1").state == "on"


# -- schedule control switch and pre-heat (user request 2026-12-14) ----------

async def _preheat(hass, **kw):
    settings = {"entity_id": CL, "preheat_enabled": True, "preheat_lead_min": 20, "preheat_delta": 0.1}
    settings.update(kw)
    await hass.services.async_call("smart_heating", "set_power_outage", settings, blocking=True)
    await hass.async_block_till_done()


async def test_preheat_runs_until_turn_off_hysteresis(hass: HomeAssistant, freezer):
    # target 22.5, hysteresis 0.5/0.5: 22.3 is idle, but 0.2 below the target
    e, r, at = await _start(hass, room="22.3", outage_in_min=40, contact_2=False)
    await _preheat(hass)
    assert _relays(hass)[0] == "off" and hass.states.get(CL).attributes["power_mode"] == "normal"
    await _tick(hass, freezer, 21)  # 19 min before the outage
    a = hass.states.get(CL).attributes
    print("\nPREHEAT", a["power_mode"], _relays(hass), a["power_preheat_at"])
    assert a["power_mode"] == "preheat" and _relays(hass)[0] == "on"
    hass.states.async_set("sensor.room", "23.0"); await hass.async_block_till_done()
    assert _relays(hass)[0] == "off"  # turn-off hysteresis reached
    hass.states.async_set("sensor.room", "22.3"); await hass.async_block_till_done()
    assert _relays(hass)[0] == "off"  # no second pre-heat, normal hysteresis
    await _tick(hass, freezer, 10)  # 9 min before: the usual turn-off
    assert hass.states.get(CL).attributes["power_mode"] == "pre_outage" and _relays(hass)[0] == "off"


async def test_preheat_stops_at_scheduled_turn_off(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass, room="22.3", outage_in_min=40, contact_2=False)
    await _preheat(hass)
    await _tick(hass, freezer, 21)
    assert _relays(hass)[0] == "on"
    await _tick(hass, freezer, 10)  # still 22.3, turn-off time comes first
    a = hass.states.get(CL).attributes
    assert a["power_mode"] == "pre_outage" and _relays(hass)[0] == "off"
    await _tick(hass, freezer, 26)  # outage did not happen: back to normal, idle at 22.3
    assert hass.states.get(CL).attributes["power_mode"] == "normal" and _relays(hass)[0] == "off"


async def test_preheat_not_needed_when_warm_enough(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass, room="22.45", outage_in_min=40, contact_2=False)
    await _preheat(hass)
    await _tick(hass, freezer, 21)
    assert hass.states.get(CL).attributes["power_mode"] == "preheat" and _relays(hass)[0] == "off"


async def test_preheat_needs_check_before_turn_off(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass, room="22.3", outage_in_min=40, contact_2=False)
    await _preheat(hass, preheat_lead_min=10)  # same as outage_pre_off_min: no window
    a = hass.states.get(CL).attributes
    assert a["power_preheat_at"] is None
    await _tick(hass, freezer, 31)
    assert hass.states.get(CL).attributes["power_mode"] == "pre_outage" and _relays(hass)[0] == "off"
    assert ("turn_on", "switch.relay1") not in r.calls


async def test_schedule_control_off(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass, room="22.3", outage_in_min=40, contact_2=False)
    await _preheat(hass, outage_control_enabled=False)
    a = hass.states.get(CL).attributes
    assert a["outage_control_enabled"] is False and a["power_outage_at"] is None and a["power_preheat_at"] is None
    assert a["power_next_outage"]  # still shown on the card
    await _tick(hass, freezer, 21)
    assert hass.states.get(CL).attributes["power_mode"] == "normal" and _relays(hass)[0] == "off"
    hass.states.async_set("sensor.room", "20.0"); await hass.async_block_till_done()
    await _tick(hass, freezer, 10)  # inside the old turn-off window: keeps heating
    assert hass.states.get(CL).attributes["power_mode"] == "normal" and _relays(hass)[0] == "on"


async def test_schedule_control_off_during_pause_resumes(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass)
    await _tick(hass, freezer, 25)
    assert _relays(hass) == ("off", "off")
    await hass.services.async_call("smart_heating", "set_power_outage",
                                   {"entity_id": CL, "outage_control_enabled": False}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(CL).attributes["power_mode"] == "normal" and _relays(hass) == ("on", "on")


async def test_schedule_control_off_keeps_inverter(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass, outage_in_min=600, template=True, freezer=freezer)
    await hass.services.async_call("smart_heating", "set_power_outage",
                                   {"entity_id": CL, "outage_control_enabled": False}, blocking=True)
    hass.states.async_set(VOLT, "235"); await hass.async_block_till_done()
    assert hass.states.get(CL).attributes["power_mode"] == "inverter" and _relays(hass) == ("off", "off")


# -- fresh data for the inverter template (live HA, 2026-12-17) --------------
# HA restarted while the house was already on the inverter; the plugs showed
# their last grid voltage (cached) for an hour and the boiler was switched on.

async def _restart(hass, e, r):
    await hass.config_entries.async_reload(e.entry_id); await hass.async_block_till_done()
    r.register(); await hass.async_block_till_done()


async def test_restart_with_stale_grid_value_waits_for_fresh_data(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass, outage_in_min=600, template=True, freezer=freezer)
    assert _relays(hass) == ("on", "on")
    await _restart(hass, e, r)
    a = hass.states.get(CL).attributes
    print("\nSTALE", a["power_mode"], a["power_wait_data"], _relays(hass))
    assert a["power_mode"] == "inverter" and a["power_wait_data"] is True
    assert _relays(hass) == ("off", "off")
    # the same (cached) value published again: still waiting
    hass.states.async_set(VOLT, "221", force_update=True); await hass.async_block_till_done()
    assert _data(hass).power_wait_data is True and _relays(hass) == ("off", "off")
    # fresh value: on the inverter, the boiler never comes on in between
    r.calls.clear()
    hass.states.async_set(VOLT, "232.7"); await hass.async_block_till_done()
    a = hass.states.get(CL).attributes
    assert a["power_mode"] == "inverter" and a["power_wait_data"] is False
    assert ("turn_on", "switch.relay1") not in r.calls and _relays(hass) == ("off", "off")
    # grid comes back
    await _tick(hass, freezer, 1)
    hass.states.async_set(VOLT, "219"); await hass.async_block_till_done()
    assert _data(hass).power_mode == "normal" and _relays(hass) == ("on", "on")


async def test_restart_on_grid_resumes_after_fresh_value(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass, outage_in_min=600, template=True, freezer=freezer)
    await _restart(hass, e, r)
    assert _data(hass).power_wait_data is True and _relays(hass)[0] == "off"
    await _tick(hass, freezer, 1)
    hass.states.async_set(VOLT, "224"); await hass.async_block_till_done()
    a = hass.states.get(CL).attributes
    assert a["power_mode"] == "normal" and a["power_wait_data"] is False and _relays(hass) == ("on", "on")


async def test_restart_sources_unknown_then_cached_value(hass: HomeAssistant, freezer):
    # MQTT sensors start unknown and then get the retained (old) value.
    e, r, at = await _start(hass, outage_in_min=600, template=True, freezer=freezer)
    hass.states.async_set(VOLT, "218"); await hass.async_block_till_done()  # last value before the restart
    hass.states.async_set(VOLT, "unknown"); await hass.async_block_till_done()
    await _restart(hass, e, r)
    hass.states.async_set(VOLT, "218"); await hass.async_block_till_done()  # retained = the same old value
    assert _data(hass).power_mode == "inverter" and _relays(hass)[0] == "off"
    hass.states.async_set(VOLT, "234"); await hass.async_block_till_done()
    assert _data(hass).power_mode == "inverter" and _data(hass).power_wait_data is False


async def test_two_plugs_one_dead(hass: HomeAssistant, freezer):
    # A plug that stays unavailable does not block; the other one decides.
    tpl = ("{% set a = states('sensor.voltage') %}{% set b = states('sensor.voltage_2') %}"
           "{% if not is_number(a) and not is_number(b) %}unavailable{% else %}"
           "{{ a | float(0) > 230 or b | float(0) > 230 }}{% endif %}")
    e, r, at = await _start(hass, outage_in_min=600)
    hass.states.async_set("sensor.voltage_2", "unavailable")
    await hass.services.async_call("smart_heating", "set_power_outage", {"entity_id": CL, "inverter_template": tpl}, blocking=True)
    await hass.async_block_till_done()
    assert _data(hass).power_wait_data is True and _relays(hass)[0] == "off"
    hass.states.async_set(VOLT, "223"); await hass.async_block_till_done()
    assert _data(hass).power_mode == "normal" and _data(hass).power_wait_data is False
    await _tick(hass, freezer, 1)
    assert _relays(hass) == ("on", "on")


async def test_saving_other_settings_keeps_decision(hass: HomeAssistant, freezer):
    e, r, at = await _start(hass, outage_in_min=600, template=True, freezer=freezer)
    r.calls.clear()
    await hass.services.async_call("smart_heating", "set_power_outage",
                                   {"entity_id": CL, "inverter_template": TPL, "outage_pre_off_min": 5}, blocking=True)
    await hass.async_block_till_done()
    assert _data(hass).power_wait_data is False and _data(hass).power_mode == "normal"
    assert r.calls == [] and _relays(hass) == ("on", "on")


# -- one fresh plug is enough (live HA, 2026-12-18) ---------------------------
# The grid came back at 00:10; plug T34 came back with 222.3 V (a new value),
# plug No1 came back with its last inverter value 234 V (cached) and sent a new
# one only at 00:22: the boiler waited 12 minutes for it.

PLUG_1, PLUG_2 = "sensor.plug_1", "sensor.plug_2"
STALE_TPL = (
    "{% set skip = stale if stale is defined else [] %}"
    "{% set ns = namespace(t=none, v=none) %}"
    "{% for e in ['sensor.plug_1', 'sensor.plug_2'] if e not in skip %}"
    "{% set s = states(e) %}"
    "{% if is_number(s) and s | float > 100 %}"
    "{% set t = states[e].last_changed %}"
    "{% if ns.t is none or t > ns.t %}{% set ns.t = t %}{% set ns.v = s | float %}{% endif %}"
    "{% endif %}{% endfor %}"
    "{{ 'unavailable' if ns.v is none else ns.v > 230.5 }}"
)
OR_TPL = ("{% set a = states('sensor.plug_1') | float(0) %}{% set b = states('sensor.plug_2') | float(0) %}"
          "{{ a > 230.5 or b > 230.5 }}")


async def _two_plugs(hass, freezer, tpl, v1="232.7", v2="234"):
    e, r, at = await _start(hass, outage_in_min=600)
    hass.states.async_set(PLUG_1, v1); hass.states.async_set(PLUG_2, v2)
    await hass.services.async_call("smart_heating", "set_power_outage", {"entity_id": CL, "inverter_template": tpl}, blocking=True)
    await hass.async_block_till_done()
    assert _data(hass).power_wait_data is True
    # both plugs send new values: on the inverter
    hass.states.async_set(PLUG_1, "232.6"); hass.states.async_set(PLUG_2, "235")
    await hass.async_block_till_done()
    assert _data(hass).power_wait_data is False and _data(hass).power_mode == "inverter"
    return e, r


async def test_grid_back_one_plug_new_value_other_cached(hass: HomeAssistant, freezer):
    await _two_plugs(hass, freezer, STALE_TPL)
    hass.states.async_set(PLUG_1, "unavailable"); hass.states.async_set(PLUG_2, "unavailable")
    await hass.async_block_till_done()
    await _tick(hass, freezer, 1)
    hass.states.async_set(PLUG_1, "222.3"); await hass.async_block_till_done()  # a new reading
    await _tick(hass, freezer, 1)
    hass.states.async_set(PLUG_2, "235"); await hass.async_block_till_done()    # its cached value
    a = hass.states.get(CL).attributes
    print("\nONE_FRESH", a["power_mode"], a["power_wait_data"], a["power_template_error"], _relays(hass))
    assert a["power_mode"] == "normal" and a["power_wait_data"] is False and a["power_template_error"] is None
    await _tick(hass, freezer, 1)
    assert _relays(hass) == ("on", "on")
    # plug 2 finally sends a new grid value: still the grid
    hass.states.async_set(PLUG_2, "219"); await hass.async_block_till_done()
    assert _data(hass).power_mode == "normal" and _data(hass).power_wait_data is False


async def test_cached_plug_first_then_fresh_plug(hass: HomeAssistant, freezer):
    await _two_plugs(hass, freezer, STALE_TPL)
    hass.states.async_set(PLUG_1, "unavailable"); hass.states.async_set(PLUG_2, "unavailable")
    await hass.async_block_till_done()
    hass.states.async_set(PLUG_2, "235"); await hass.async_block_till_done()    # cached, comes first
    a = hass.states.get(CL).attributes
    assert a["power_mode"] == "inverter" and a["power_wait_data"] is True and a["power_template_error"] is None
    hass.states.async_set(PLUG_1, "222.3"); await hass.async_block_till_done()
    assert _data(hass).power_mode == "normal" and _data(hass).power_wait_data is False


async def test_inverter_again_cached_grid_plug_skipped(hass: HomeAssistant, freezer):
    # On the grid; plug 2 drops out and comes back with its old grid value
    # while plug 1 already shows the inverter: the cached grid value is skipped.
    await _two_plugs(hass, freezer, STALE_TPL)
    hass.states.async_set(PLUG_1, "222"); hass.states.async_set(PLUG_2, "219"); await hass.async_block_till_done()
    assert _data(hass).power_mode == "normal"
    hass.states.async_set(PLUG_2, "unavailable"); await hass.async_block_till_done()
    hass.states.async_set(PLUG_1, "232.7"); await hass.async_block_till_done()
    assert _data(hass).power_mode == "inverter"
    hass.states.async_set(PLUG_2, "219"); await hass.async_block_till_done()   # cached grid value
    a = hass.states.get(CL).attributes
    assert a["power_mode"] == "inverter" and a["power_wait_data"] is False


async def test_template_without_stale_still_waits_for_every_plug(hass: HomeAssistant, freezer):
    await _two_plugs(hass, freezer, OR_TPL)
    hass.states.async_set(PLUG_1, "unavailable"); hass.states.async_set(PLUG_2, "unavailable")
    await hass.async_block_till_done()
    hass.states.async_set(PLUG_1, "222.3"); hass.states.async_set(PLUG_2, "235"); await hass.async_block_till_done()
    assert _data(hass).power_mode == "inverter" and _data(hass).power_wait_data is True
    hass.states.async_set(PLUG_2, "219"); await hass.async_block_till_done()
    assert _data(hass).power_mode == "normal" and _data(hass).power_wait_data is False


# -- steady plugs after a restart (live HA, 2026-12-18 08:08) ------------------
# After a restart both plugs showed a steady 220 V and sent nothing new: the
# boiler waited for fresh data with the grid on.

async def test_steady_plugs_wait_ends_after_limit(hass: HomeAssistant, freezer):
    await _two_plugs(hass, freezer, STALE_TPL)
    hass.states.async_set(PLUG_1, "unavailable"); hass.states.async_set(PLUG_2, "unavailable")
    await hass.async_block_till_done()
    hass.states.async_set(PLUG_1, "232.6"); hass.states.async_set(PLUG_2, "235")  # same values: suspect
    await hass.async_block_till_done()
    assert _data(hass).power_wait_data is True
    await _tick(hass, freezer, 10)
    assert _data(hass).power_wait_data is True
    hass.states.async_set(PLUG_1, "unavailable"); hass.states.async_set(PLUG_2, "unavailable")
    await hass.async_block_till_done()
    await _tick(hass, freezer, 1)
    hass.states.async_set(PLUG_1, "219"); hass.states.async_set(PLUG_2, "220")
    await hass.async_block_till_done()
    # new values: the grid at once
    assert _data(hass).power_wait_data is False and _data(hass).power_mode == "normal"


async def test_cached_values_trusted_after_limit(hass: HomeAssistant, freezer):
    await _two_plugs(hass, freezer, STALE_TPL)
    hass.states.async_set(PLUG_1, "222"); hass.states.async_set(PLUG_2, "219"); await hass.async_block_till_done()
    assert _data(hass).power_mode == "normal"
    hass.states.async_set(PLUG_1, "unavailable"); hass.states.async_set(PLUG_2, "unavailable")
    await hass.async_block_till_done()
    hass.states.async_set(PLUG_1, "222"); hass.states.async_set(PLUG_2, "219")  # same as before: suspect
    await hass.async_block_till_done()
    a = hass.states.get(CL).attributes
    assert a["power_wait_data"] is True and a["power_mode"] == "inverter"
    await _tick(hass, freezer, 14)
    assert _data(hass).power_wait_data is True
    await _tick(hass, freezer, 2)
    a = hass.states.get(CL).attributes
    assert a["power_wait_data"] is False and a["power_mode"] == "normal" and a["power_template_error"] is None


async def test_gate_start_value_other_than_last_seen_is_fresh(hass: HomeAssistant, freezer):
    # Last values seen before a restart differ from the current ones: new readings.
    await _two_plugs(hass, freezer, STALE_TPL)
    hass.states.async_set(PLUG_1, "220"); hass.states.async_set(PLUG_2, "220"); await hass.async_block_till_done()
    d = _data(hass)
    d._power_last = {PLUG_1: "227", PLUG_2: "224.7"}
    await hass.services.async_call("smart_heating", "set_power_outage", {"entity_id": CL, "inverter_template": "{# changed #}" + STALE_TPL}, blocking=True)
    await hass.async_block_till_done()
    assert d.power_wait_data is False and d.power_mode == "normal"


async def test_gate_start_same_as_last_seen_waits(hass: HomeAssistant, freezer):
    await _two_plugs(hass, freezer, STALE_TPL)
    d = _data(hass)
    await hass.services.async_call("smart_heating", "set_power_outage", {"entity_id": CL, "inverter_template": "{# changed #}" + STALE_TPL}, blocking=True)
    await hass.async_block_till_done()
    assert d.power_wait_data is True


def _room_fresh(hass):
    return hass.states.get(CL).attributes.get("room_temperature_fresh")


async def test_room_value_at_start_unconfirmed_until_new_reading(hass: HomeAssistant, freezer):
    # After an HA restart a battery sensor shows its cached value until it reports again.
    await _start(hass, room="22.54")
    assert _room_fresh(hass) is False
    hass.states.async_set("sensor.room", "21.26"); await hass.async_block_till_done()
    assert _room_fresh(hass) is True
    assert hass.states.get(CL).attributes["current_temperature"] == 21.3


async def test_room_value_trusted_after_limit(hass: HomeAssistant, freezer):
    await _start(hass, room="21.0")
    assert _room_fresh(hass) is False
    await _tick(hass, freezer, 16)
    assert _room_fresh(hass) is True


async def test_room_back_from_unavailable_unconfirmed_again(hass: HomeAssistant, freezer):
    await _start(hass, room="21.0")
    hass.states.async_set("sensor.room", "21.1"); await hass.async_block_till_done()
    assert _room_fresh(hass) is True
    hass.states.async_set("sensor.room", "unavailable"); await hass.async_block_till_done()
    hass.states.async_set("sensor.room", "22.5"); await hass.async_block_till_done()
    assert _room_fresh(hass) is False
    hass.states.async_set("sensor.room", "21.3"); await hass.async_block_till_done()
    assert _room_fresh(hass) is True
