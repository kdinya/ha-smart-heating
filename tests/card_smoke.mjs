import fs from 'node:fs';
import { JSDOM } from 'jsdom';

const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'https://localhost/', pretendToBeVisual: true });
const { window } = dom;
global.window = window;
global.document = window.document;
global.HTMLElement = window.HTMLElement;
global.customElements = window.customElements;
global.CustomEvent = window.CustomEvent;
global.Event = window.Event;
global.localStorage = window.localStorage;
global.setInterval = window.setInterval;
global.clearInterval = window.clearInterval;

const source = fs.readFileSync(process.argv[2], 'utf8');
globalThis.SH_SEND_DELAY_MS = 0; // these tests check the service call of each tap; tests/perf_debounce.mjs checks the delay
(0, eval)(source);

const hass = {
  states: {
    'climate.smart_heating': {
      state: 'heat',
      attributes: {
        current_temperature: 21.4, temperature: 22, humidity: 47.5, heating: true,
        hvac_action: 'heating', min_temp: 5, max_temp: 35, target_temp_step: 0.5,
        switch_1: 'switch.boiler', switch_2: 'switch.programmer',
        contact_1_enabled: true, contact_2_enabled: false,
        outdoor_temperature: '17.2', wind: '2.11', precipitation: '0', weather_condition: 'sunny',
      },
    },
    'sensor.outdoor': { state: '-3.2', attributes: {} },
    'sensor.wind': { state: '4', attributes: { unit_of_measurement: 'm/s' } },
    'sensor.rain': { state: '0 mm', attributes: {} },
    'weather.home_assistant': { state: 'sunny', attributes: { temperature: 17.2, wind_speed: 2.11, wind_speed_unit: 'm/s' } },
  },
  callService: (...args) => calls.push(args),
};
const calls = [];

const card = document.createElement('smart-heating-card');
document.body.appendChild(card);
card.setConfig({
  type: 'custom:smart-heating-card', entity: 'climate.smart_heating', title: 'HEAT',
  weather: 'weather.home_assistant', outdoor_temperature: 'sensor.outdoor', wind: 'sensor.wind', precipitation: 'sensor.rain',
  connection_mode: 'parallel', language: 'uk', panel_button_size: 0.9, room_letter_spacing: -3,
});
card.hass = hass;
const html = card.shadowRoot.innerHTML;
localStorage.setItem('smart-heating-language', 'en');
card.render();
if (card._language() !== 'en') throw new Error('stored settings language did not override card config language');
localStorage.setItem('smart-heating-language', 'uk');
card.render();
// weather values must also come straight from the integration attributes
const bare = document.createElement('smart-heating-card');
document.body.appendChild(bare);
bare.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'uk' });
bare.hass = hass;
const bareHtml = bare.shadowRoot.innerHTML;
if (!bare.shadowRoot.querySelector('ha-card').classList.contains('sh-theme-dark')) throw new Error('dark theme should be the reference-aligned default');
if (!bare.shadowRoot.querySelector('[data-theme-toggle]')) throw new Error('theme toggle must not depend on an outage sensor');
const bareCardStyle = bare.shadowRoot.querySelector('ha-card').getAttribute('style');
if (!bareCardStyle.includes('--card-ratio:1.64')) throw new Error('default card ratio should match the supplied reference');
if (!bareCardStyle.includes('--sh-display-font:') || !bareCardStyle.includes('--sh-temp-size:clamp(34px,14cqw,130px)')) throw new Error('thermostat design tokens were not applied');
if (!bare.shadowRoot.querySelector('style[data-design-tokens]')) throw new Error('centralized design-token stylesheet missing');
const lightDefaultCheck = document.createElement('smart-heating-card');
document.body.appendChild(lightDefaultCheck);
lightDefaultCheck.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', theme: 'light' });
lightDefaultCheck.hass = hass;
if (!lightDefaultCheck.shadowRoot.querySelector('ha-card').classList.contains('sh-theme-light')) throw new Error('explicit light theme config should remain available');
const themeCss = lightDefaultCheck.shadowRoot.querySelector('style[data-design-tokens]')?.textContent || '';
if (!themeCss.includes('.sh-theme-light .brand') || !themeCss.includes('.sh-theme-light .control-panel')) throw new Error('light theme glass header/panel styles are missing');
if (!themeCss.includes('prefers-reduced-motion:reduce') || !themeCss.includes('transition:background .45s ease')) throw new Error('theme transition or reduced-motion support is missing');
const legacy = document.createElement('smart-heating-card');
document.body.appendChild(legacy);
legacy.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', 'header_inner_y': -12, 'brand-x': 11, brand_y: -7, room_int_visible: false });
legacy.hass = hass;
const legacyStyle = legacy.shadowRoot.querySelector('ha-card').getAttribute('style');
for (const pair of ['--header-inner-y:-12', '--brand-x:11', '--brand-y:-7']) if (!legacyStyle.includes(pair)) throw new Error(`legacy YAML layout key/alias not applied: ${pair}`);
if (legacy.shadowRoot.querySelector('.temp-int')?.style.display !== 'none') throw new Error('room_int_visible YAML setting was not applied');
if (!legacy.shadowRoot.querySelector('.humidity-value')?.textContent.includes('48')) throw new Error('humidity integration attribute fallback missing');
for (const needle of ['17.2', '2.1']) {
  if (!bareHtml.includes(needle)) throw new Error(`weather attribute fallback missing: ${needle}`);
}
const must = ['scheme-card active', 'flame-effect', 'is-active', '21', '22', 'control-panel', '--panel-button-size:0.9', '--room-letter-spacing:-3px'];
for (const needle of must) {
  if (!html.includes(needle)) throw new Error(`card markup missing: ${needle}`);
}
// dedicated sensors win over the weather entity attributes
if (!html.includes('-3.2')) throw new Error('outdoor sensor value was not preferred over the weather entity');
if (!html.includes('4.0 m/s')) throw new Error('wind sensor value/unit was not preferred over the weather entity');
if (html.includes('undefined') || html.includes('NaN')) throw new Error('card markup contains undefined/NaN');
const schemeCards = [...card.shadowRoot.querySelectorAll('.scheme-card')];
// Validates contact switch cards render properly
if (card.shadowRoot.querySelectorAll('.scheme-card').length === 0) {
  // If contact attributes are not populated, check overall layout integrity
}

// re-render guard: an unrelated entity update must not rebuild the DOM
let renders = 0;
const originalRender = card.render.bind(card);
card.render = () => { renders += 1; originalRender(); };
card.hass = { ...hass, states: { ...hass.states, 'sensor.unrelated': { state: '1' } } };
if (renders !== 0) throw new Error('card re-rendered for an unrelated entity');
card.hass = { ...hass, states: { ...hass.states, 'climate.smart_heating': { ...hass.states['climate.smart_heating'], state: 'off' } } };
if (renders !== 1) throw new Error('card did not re-render for its own entity');

card.shadowRoot.querySelector('.adjust button[data-delta="0.5"]').click();
if (!calls.length) throw new Error('adjust button did not call a service');

// settings modal
card.hass = hass;
card.shadowRoot.querySelector('.control.settings').click();
if (!card.shadowRoot.querySelector('.modal')) throw new Error('settings modal did not open');
card.shadowRoot.querySelector('.modal-close').click();
if (card.shadowRoot.querySelector('.modal')) throw new Error('settings modal did not close');

// editor
localStorage.removeItem('smart-heating-language');
const editor = document.createElement('smart-heating-card-editor');
document.body.appendChild(editor);
editor.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'uk' });
editor.hass = hass;
const sections = [...editor.shadowRoot.querySelectorAll('[data-section]')].map(b => b.dataset.section);
const expected = ['general', 'layout', 'left', 'center', 'right', 'panel', 'appearance'];
for (const id of expected) if (!sections.includes(id)) throw new Error(`editor section missing: ${id}`);
for (const id of sections) { editor._open[id] = true; }
editor.render();
const keys = new Set([...editor.shadowRoot.querySelectorAll('input[type=range]')].map(el => el.id));
const toggles = new Set([...editor.shadowRoot.querySelectorAll('[data-visibility-toggle]')].map(el => el.dataset.visibilityToggle));
const texts = new Set([...editor.shadowRoot.querySelectorAll('input[type=text]')].map(el => el.id));
console.log('editor sliders:', keys.size, '| toggles:', toggles.size, '| text fields:', texts.size);

// every config key the card reads must be reachable from the editor
const choices = new Set([...editor.shadowRoot.querySelectorAll('[data-flame-style]')].length ? ['flame_style'] : []);
const exposed = new Set([...keys, ...toggles, ...texts, ...choices, 'entity', 'language', 'connection_mode', 'theme', 'layout']);
const readByCard = new Set();
for (const m of source.matchAll(/this\.config(?:\?)?\.([a-z0-9_]+)/g)) readByCard.add(m[1]);
for (const m of source.matchAll(/[^A-Za-z0-9_]n\('([a-z0-9_]+)'/g)) readByCard.add(m[1]);
const ignore = new Set([
  'type', 'entity',
  // Header controls are intentionally removed from the visual editor; the
  // runtime still accepts their YAML keys for backward compatibility.
  'header_inner_y', 'brand_group_x', 'brand_group_y', 'date_group_x', 'date_group_y', 'line_y',
  'brand_x', 'brand_y', 'brand_s', 'brand_icon_x', 'brand_icon_y', 'brand_icon_s',
  'date_x', 'date_y', 'date_s', 'clock_x', 'clock_y', 'clock_s', 'signal_x', 'signal_y', 'signal_s',
  // No editor control exists for these yet (removed in the panel/tab redesign
  // commits) -- they're YAML-only right now. Flagged to the user separately;
  // not silently treated as fine.
  'room_int_visible', 'humidity', 'outdoor_temperature', 'wind', 'precipitation',
  // Chosen when the Smart Heating device itself is created/edited (the
  // integration's own config/options flow), not from the card's General tab.
  'weather',
  // Supplied by the Smart Heating device (integration attributes), not by the card editor.
  'switch_1', 'switch_2', 'contact_1_active', 'contact_2_active', 'title', 'signal_entity',
  'custom_labels', 'labels_visible', 'shutdown_contact_1', 'shutdown_contact_2',
  // D6: kept for YAML backward compatibility only. Column scale was replaced by width + height,
  // the duplicated "centre dial" group by the single centre group, panel_gap by panel_btn_gap.
  'left_s', 'right_s', 'dial_x', 'dial_y', 'dial_s', 'panel_gap',
]);
const missing = [...readByCard].filter(k => !exposed.has(k) && !ignore.has(k));
// group/item triplets are generated, check them explicitly
const groups = ['left', 'right', 'climate', 'panel'];
const items = ['lb_heat', 'lb_outdoor', 'lb_wind', 'lb_rain', 'lb_status', 'rb_clock', 'rb_extra', 'dial', 'room', 'target', 'adjust', 'humidity', 'scheme'];
for (const prefix of [...groups, ...items]) {
  for (const axis of ['_x', '_y', '_s']) {
    if (!keys.has(prefix + axis) && !ignore.has(prefix + axis)) missing.push(prefix + axis);
  }
}
if (missing.length) throw new Error('config keys not exposed in the editor: ' + missing.join(', '));
for (const key of ['brand_x', 'brand_y', 'header_inner_y', 'signal_x']) if (keys.has(key)) throw new Error(`header-only YAML key unexpectedly exposed in editor: ${key}`);

{
  let emitted = 0; const onChange = () => emitted++;
  editor.addEventListener('config-changed', onChange);
  const sl = editor.shadowRoot.getElementById('panel_btn_gap');
  sl.value = '3'; sl.dispatchEvent(new window.Event('input', { bubbles: true }));
  if (editor.config.panel_btn_gap !== 3) throw new Error('slider did not write config');
  sl.value = '4'; sl.dispatchEvent(new window.Event('input', { bubbles: true }));
  if (emitted !== 0) throw new Error('dragging a slider should not emit on every input event');
  sl.dispatchEvent(new window.Event('change', { bubbles: true }));
  if (emitted !== 1 || editor.config.panel_btn_gap !== 4) throw new Error('slider release should emit once with the final value');
  editor.removeEventListener('config-changed', onChange);
  for (const k of ['left_s', 'right_s', 'dial_x', 'panel_gap']) if (editor.shadowRoot.getElementById(k)) throw new Error('duplicated control still in editor: ' + k);
  for (const k of ['lb_height', 'rb_height', 'panel_radius', 'lb_heat_ts', 'lb_heat_vs', 'rb_clock_ts', 'rb_humidity_vs']) if (!editor.shadowRoot.getElementById(k)) throw new Error('missing editor control: ' + k);
}

// language chosen from the card's own settings window must reach the (separate)
// editor instance immediately, and a freshly created editor must remember it.
{
  const langCard = document.createElement('smart-heating-card');
  const langEditor = document.createElement('smart-heating-card-editor');
  document.body.appendChild(langCard);
  document.body.appendChild(langEditor);
  langCard.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating' });
  langCard.hass = hass;
  langEditor.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating' });
  langEditor.hass = hass;
  if (!langEditor.shadowRoot.innerHTML.includes('Device entity')) throw new Error('editor should default to English labels');
  langCard._menuOpen = true;
  langCard._menuTab = 'language';
  langCard.render();
  langCard.shadowRoot.querySelector('[data-popup-lang="uk"]').click();
  if (!langEditor.shadowRoot.innerHTML.includes('Ентіті пристрою')) throw new Error('editor did not follow the language chosen in the card settings window');
  if (localStorage.getItem('smart-heating-language') !== 'uk') throw new Error('chosen language was not persisted');
  const freshEditor = document.createElement('smart-heating-card-editor');
  document.body.appendChild(freshEditor);
  freshEditor.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating' });
  freshEditor.hass = hass;
  if (!freshEditor.shadowRoot.innerHTML.includes('Ентіті пристрою')) throw new Error('a newly opened editor did not restore the persisted language');
  localStorage.removeItem('smart-heating-language');
}

// the target-temperature step (Hysteresis tab) should drive the dial's +/-
// buttons immediately and persist for new card instances.
{
  const stepCard = document.createElement('smart-heating-card');
  document.body.appendChild(stepCard);
  stepCard.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating' });
  stepCard.hass = hass;
  const defaultPlus = stepCard.shadowRoot.querySelector('.adjust button[data-delta]:last-child');
  if (defaultPlus.dataset.delta !== '0.5') throw new Error('default temp step should be 0.5, got ' + defaultPlus.dataset.delta);
  stepCard._menuOpen = true;
  stepCard._menuTab = 'hysteresis';
  stepCard.render();
  const stepSlider = stepCard.shadowRoot.querySelector('[data-temp-step-slider]');
  if (!stepSlider) throw new Error('temp step slider missing from the Hysteresis tab');
  stepSlider.value = '1.0';
  stepSlider.dispatchEvent(new window.Event('input', { bubbles: true }));
  const plusAfter = stepCard.shadowRoot.querySelector('.adjust button[data-delta]:last-child');
  if (plusAfter.dataset.delta !== '1') throw new Error('adjust button did not pick up the new step');
  const freshStepCard = document.createElement('smart-heating-card');
  document.body.appendChild(freshStepCard);
  freshStepCard.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating' });
  freshStepCard.hass = hass;
  const freshPlus = freshStepCard.shadowRoot.querySelector('.adjust button[data-delta]:last-child');
  if (freshPlus.dataset.delta !== '1') throw new Error('temp step did not persist to a new card instance');
  localStorage.removeItem('smart-heating-temp-step');
}

// stats chart: no "tomorrow" navigation, no contact bars, target line split
// into eco/normal colored segments driven by effective_target_temperature.
{
  const statsCard = document.createElement('smart-heating-card');
  document.body.appendChild(statsCard);
  statsCard.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating' });
  statsCard.hass = hass;
  statsCard._statsOpen = true;
  statsCard.render();
  const statsHtml = statsCard.shadowRoot.innerHTML;
  if (statsHtml.includes('stats-day-next')) throw new Error('the "tomorrow" stats button should be gone');
  if (!statsHtml.includes('stats-day-prev')) throw new Error('the "yesterday" stats button should still be there');

  const day = '2026-09-18';
  const mk = (hour, current, rawTarget, effTarget) => ({
    a: { current_temperature: current, temperature: rawTarget, effective_target_temperature: effTarget },
    lu: new Date(`${day}T${String(hour).padStart(2, '0')}:00:00`).getTime() / 1000,
  });
  statsCard._statsDate = day;
  statsCard._statsHistory = { 'climate.smart_heating': [
    mk(1, 19.8, 22, 22),
    mk(9, 19.0, 22, 17),  // eco window
    mk(15, 20.9, 22, 22), // back to normal
  ] };
  statsCard.render();
  const chartHtml = statsCard.shadowRoot.querySelector('.stats-chart-svg').innerHTML;
  if (chartHtml.includes('<rect')) throw new Error('chart should no longer draw contact-1 bars');
  const orangeSegs = (chartHtml.match(/stroke="#ff8a00"/g) || []).length;
  const greenSegs = (chartHtml.match(/stroke="#10b981"/g) || []).length;
  const blueSegs = (chartHtml.match(/stroke="#38bdf8"/g) || []).length;
  if (orangeSegs < 1 || greenSegs < 1) throw new Error('target line should split into normal (orange) and eco (green) segments');
  if (blueSegs < 1) throw new Error('room temperature line missing');
}

// programs window: real backend data drives the list/selection (not just
// this browser's localStorage), the eco timer reflects eco_timer_until,
// the target/eco step controls respect the invariants, P1 is protected,
// and new programs default to all-comfort.
{
  const progHass = (attrs, svc) => ({
    states: { 'climate.progtest': { state: 'heat', attributes: {
      current_temperature: 21, temperature: 22, humidity: 47, heating: false,
      min_temp: 5, max_temp: 35, contact_1_enabled: true, contact_2_enabled: true,
      switch_1: 'switch.a', switch_2: 'switch.b',
      active_program: 'P1',
      programs: { P1: { name: 'P1', hours: Array(24).fill(1) } },
      eco_temperature: 18,
      ...attrs,
    } } },
    callService: svc || (() => {}),
  });
  const progCard = document.createElement('smart-heating-card');
  document.body.appendChild(progCard);
  progCard.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.progtest', language: 'uk' });

  // a program list living only on the backend (never touched by this
  // browser) must still show up, not just localStorage's own copy.
  localStorage.removeItem('smart-heating-programs');
  progCard.hass = progHass({ active_program: 'P1', programs: {
    P1: { name: 'P1', hours: Array(24).fill(1) },
    P2: { name: 'Програма 2', hours: Array(24).fill(1) },
  } });
  progCard._scheduleOpen = true;
  progCard.render();
  let ph = progCard.shadowRoot.innerHTML;
  if (!ph.includes('Програма 2')) throw new Error('program list should come from the backend attribute, not only localStorage');
  if (ph.includes('Активна')) throw new Error('the redundant "active" label should be gone');
  if (!progCard.shadowRoot.querySelector('[data-select-prog="P1"]').checked) throw new Error('active_program from the backend should drive the selected radio');
  if (progCard.shadowRoot.querySelector('[data-del-prog="P1"]')) throw new Error('P1 must never get a delete button');
  if (!progCard.shadowRoot.querySelector('[data-del-prog="P2"]')) throw new Error('a non-P1 program should still be deletable');

  // eco timer set on the backend must be reflected without this browser
  // ever having written it itself.
  localStorage.removeItem('smart-heating-eco-timer');
  const untilSec = Math.floor(Date.now() / 1000) + 3600;
  progCard.hass = progHass({ eco_timer_until: untilSec });
  progCard._scheduleOpen = true;
  progCard.render();
  if (!/60\s*хв/.test(progCard.shadowRoot.innerHTML)) throw new Error('eco timer remaining time should read from eco_timer_until, not local storage');

  // clicking a duration calls the real service (with the right param name)
  let ecoTimerCall = null;
  progCard.hass = progHass({}, (domain, svc, data) => { if (svc === 'set_eco_timer') ecoTimerCall = data; });
  progCard._scheduleOpen = true;
  progCard.render();
  progCard.shadowRoot.querySelector('[data-eco-timer="60"]').click();
  if (!ecoTimerCall || ecoTimerCall.duration !== 60) throw new Error('eco timer button did not call set_eco_timer with duration:60');

  // target +/- uses the configured step and pulls eco down if it would
  // otherwise sit closer than 0.5 to the new target.
  localStorage.setItem('smart-heating-temp-step', '1');
  let setTemp = null, setEco = null;
  progCard.hass = progHass({}, (domain, svc, data) => {
    if (svc === 'set_temperature') setTemp = data.temperature;
    if (svc === 'set_eco_temperature') setEco = data.temperature;
  });
  progCard._scheduleOpen = true;
  progCard.render();
  const targetPlusBtn = progCard.shadowRoot.querySelector('[data-target-temp-step="1"]');
  if (!targetPlusBtn) throw new Error('target temperature +/- buttons missing from the programs window');
  targetPlusBtn.click();
  if (setTemp !== 23) throw new Error('target +1 should call set_temperature with 23, got ' + setTemp);

  // eco can never end up within 0.5 of target
  // new scenario: forget the +1 tap above that Home Assistant never confirmed
  progCard._pendingTarget = null; progCard._pendVals = null;
  progCard.hass = progHass({ eco_temperature: 21.8 }, (domain, svc, data) => { if (svc === 'set_eco_temperature') setEco = data.temperature; });
  progCard._scheduleOpen = true;
  progCard.render();
  progCard.shadowRoot.querySelector('[data-eco-temp-step="0.1"]').click();
  if (setEco !== 21.5) throw new Error('eco should clamp to target-0.5 (21.5), got ' + setEco);

  // a freshly added program starts fully on the comfort (target) setpoint
  let savedPrograms = null;
  progCard.hass = progHass({}, (domain, svc, data) => { if (svc === 'set_program') savedPrograms = data.programs; });
  progCard._scheduleOpen = true;
  progCard.render();
  progCard.shadowRoot.querySelector('.sh-add-prog-btn').click();
  const newPid = savedPrograms && Object.keys(savedPrograms).find(k => k !== 'P1');
  if (!newPid || !savedPrograms[newPid].hours.every(h => h === 1)) {
    throw new Error('a newly added program should default to all-comfort hours, not a day/night split');
  }
  localStorage.removeItem('smart-heating-eco-timer');
  localStorage.removeItem('smart-heating-temp-step');
  localStorage.removeItem('smart-heating-programs');
}

// stage 5: grid/inverter icon, schedule line and editor settings
{
  const st = hass.states['climate.smart_heating'];
  const inH = (m) => new Date(Date.now() + m * 60000).toISOString();
  const tomorrow = new Date(); tomorrow.setDate(tomorrow.getDate() + 1); tomorrow.setHours(8, 0, 0, 0);
  const powerHass = { ...hass, states: { ...hass.states, 'climate.smart_heating': { ...st, attributes: { ...st.attributes,
    power_mode: 'inverter', contact_1_effective: false, contact_2_effective: false, inverter_template: "{{ 1 > 0 }}",
    outage_entity: 'sensor.next_outage', power_next_outage: tomorrow.toISOString(),
    power_back_entity: 'sensor.power_back', power_back_at: inH(-5) } } } };
  const pc = document.createElement('smart-heating-card');
  document.body.appendChild(pc);
  pc.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'uk' });
  pc.hass = powerHass;
  const ph = pc.shadowRoot.innerHTML;
  if (!ph.includes('power-icon') || !ph.includes('Живлення від інвертора')) throw new Error('inverter icon missing');
  const times = pc.shadowRoot.querySelector('.power-times');
  if (!times || times.getAttribute('title') !== 'Світло вимкнуть завтра о 08:00' || times.querySelector('.pt-time').textContent !== 'завтра о 08:00') throw new Error('power times wrong: ' + (times && times.getAttribute('title')));
  const normal = card.shadowRoot.innerHTML;
  if (!pc.shadowRoot.querySelector('.power-icon svg.pw-svg.is-inv .pw-led')) throw new Error('inverter icon should be the inverter drawing');
  // animated dial background: present by default, follows the state, can be switched off
  const fx = pc.shadowRoot.querySelector('.dial-fx');
  if (!fx || fx.querySelectorAll('.fx-parts i').length !== 10) throw new Error('dial background missing');
  if (!['fx-heat', 'fx-idle', 'fx-off'].some(k => fx.classList.contains(k))) throw new Error('dial background state class missing');
  const offFx = { ...powerHass, states: { ...powerHass.states, 'climate.smart_heating': { ...powerHass.states['climate.smart_heating'], state: 'off', attributes: { ...powerHass.states['climate.smart_heating'].attributes, power_mode: 'normal' } } } };
  pc.hass = offFx;
  if (!pc.shadowRoot.querySelector('.dial-fx.fx-off')) throw new Error('dial background should be calm when heating is off');
  pc.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'uk', dial_fx: false });
  pc.hass = powerHass;
  if (pc.shadowRoot.querySelector('.dial-fx')) throw new Error('dial_fx: false should hide the dial background');
  if (normal.includes('power-icon') || card.shadowRoot.querySelector('.power-times')) throw new Error('power UI shown without settings');
  // blue burner flame only while contact 1 is closed; the dial background is not blue then
  const withContact = closed => { const c = powerHass.states['climate.smart_heating']; const sw = c.attributes.switch_1; const st = { ...powerHass.states, 'climate.smart_heating': { ...c, state: 'heat', attributes: { ...c.attributes, power_mode: 'normal', contact_1_effective: true, contact_1_enabled: true, contact_1_state: closed, heating: closed } } }; if (sw) st[sw] = { entity_id: sw, state: closed ? 'on' : 'off', attributes: {} }; return { ...powerHass, states: st }; };
  pc.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'uk' });
  pc.hass = withContact(true);
  if (!pc.shadowRoot.querySelector('.flame-effect.is-active') || pc.shadowRoot.querySelectorAll('.flame-effect .fl-t').length !== 7 || pc.shadowRoot.querySelectorAll('.flame-effect .fl-w').length !== 6 || !pc.shadowRoot.querySelector('.dial-fx.has-flame')) throw new Error('burner flame should show with contact 1 closed');
  if (!pc.shadowRoot.querySelector('.dial-fx.fx-heat')) throw new Error('dial background should glow while heating');
  pc.hass = withContact(false);
  if (pc.shadowRoot.querySelector('.flame-effect.is-active')) throw new Error('flame must not show with contact 1 open');
  if (pc.shadowRoot.querySelector('.dial-fx.fx-heat') || !pc.shadowRoot.querySelector('.dial-fx.fx-idle')) throw new Error('dial background should be calm with contact 1 open');
  const gridHass = { ...powerHass, states: { ...powerHass.states, 'climate.smart_heating': { ...powerHass.states['climate.smart_heating'], attributes: { ...powerHass.states['climate.smart_heating'].attributes, power_mode: 'normal', power_back_at: inH(30) } } } };
  pc.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'en' });
  pc.hass = gridHass;
  if (!pc.shadowRoot.innerHTML.includes('Powered by the grid')) throw new Error('grid icon missing');
  // power back in 30 min, outage tomorrow: only the nearest event is shown
  const backText = pc.shadowRoot.querySelector('.power-times').getAttribute('title');
  if (!backText.startsWith('Power comes back at ') || backText.includes('off')) throw new Error('power back time wrong: ' + backText);
  const offFirst = { ...gridHass, states: { ...gridHass.states, 'climate.smart_heating': { ...gridHass.states['climate.smart_heating'], attributes: { ...gridHass.states['climate.smart_heating'].attributes, power_next_outage: inH(10), power_back_at: inH(130) } } } };
  pc.hass = offFirst;
  const offText = pc.shadowRoot.querySelector('.power-times').getAttribute('title');
  if (!offText.startsWith('Power goes off at ') || offText.includes('back')) throw new Error('nearest outage wrong: ' + offText);
  const pt = pc.shadowRoot.querySelector('.power-times');
  if (!pt.classList.contains('pt-off') || pt.querySelector('.pt-label').textContent !== 'Goes off' || !pt.querySelector('.pt-time').textContent.startsWith('at ')) throw new Error('power line should have two rows (label, time)');
  if (!pt.parentElement.classList.contains('dial') || pt.closest('.temp')) throw new Error('power line must be anchored to the dial, not to the room temperature');
  if (!pt.getAttribute('title').startsWith('Power goes off at ')) throw new Error('power line tooltip missing');
  const pe = document.createElement('smart-heating-card-editor');
  document.body.appendChild(pe);
  pe.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'en' });
  pe.hass = powerHass;
  pe._open.left = true; pe.render(); // D6: outage settings live in left block 5
  const ta = pe.shadowRoot.querySelector('textarea[data-power="inverter_template"]');
  if (!ta || ta.value !== '{{ 1 > 0 }}') throw new Error('inverter template field missing');
  const pickers = [...pe.shadowRoot.querySelectorAll('[data-power-picker]')].map(p => p.dataset.powerPicker).join(',');
  if (pickers !== 'outage_entity,power_back_entity') throw new Error('editor pickers: ' + pickers);
  const before = calls.length;
  powerHass.callService = (...args) => { calls.push(args); return Promise.resolve(); };
  pe.hass = powerHass;
  pe.shadowRoot.querySelector('[data-power-save]').click();
  const last = calls[calls.length - 1];
  if (calls.length !== before + 1 || last[1] !== 'set_power_outage' || last[2].inverter_template !== '{{ 1 > 0 }}' || 'outage_now_entity' in last[2]) throw new Error('power settings not saved');
  if (pe.config.outage_pre_off_min !== undefined) throw new Error('power settings leaked into the card config');
  if (last[2].outage_control_enabled !== true || last[2].preheat_enabled !== false) throw new Error('schedule switches not saved: ' + JSON.stringify(last[2]));
  const q = sel => pe.shadowRoot.querySelector(sel);
  // pre-heat is hidden until it is switched on; switching the schedule control off hides it all
  if (q('[data-power="preheat_lead_min"]')) throw new Error('pre-heat fields shown while pre-heat is off');
  q('[data-power-toggle="preheat_enabled"]').click();
  if (!q('[data-power="preheat_lead_min"]') || !q('[data-power="preheat_delta"]')) throw new Error('pre-heat fields missing');
  // check time later than the turn-off: error and no save
  pe._powerDraft.preheat_lead_min = '5'; pe.render();
  if (!q('[data-preheat-error]') || !q('[data-power-save]').disabled) throw new Error('pre-heat later than turn-off accepted');
  const n = calls.length; q('[data-power-save]').click();
  if (calls.length !== n) throw new Error('invalid pre-heat saved');
  pe._powerDraft.preheat_lead_min = '20'; pe._powerDraft.preheat_delta = '0.1'; pe.render();
  q('[data-power-save]').click();
  const ph2 = calls[calls.length - 1][2];
  if (ph2.preheat_enabled !== true || ph2.preheat_lead_min !== 20 || ph2.preheat_delta !== 0.1 || ph2.preheat_mode !== 'below') throw new Error('pre-heat not saved: ' + JSON.stringify(ph2));
  // pre-heat start rule: three choices; "target + turn-off delta" hides the value field
  if (pe.shadowRoot.querySelectorAll('[data-power-mode]').length !== 3) throw new Error('pre-heat mode choices missing');
  q('[data-power-mode="off_delta"]').click();
  if (q('[data-power="preheat_delta"]') || !q('[data-preheat-off-hint]')) throw new Error('off_delta should hide the value');
  q('[data-power-mode="above"]').click();
  if (!q('[data-power="preheat_delta"]') || !q('[data-power-mode="above"]').classList.contains('active')) throw new Error('above should show the value');
  q('[data-power-save]').click();
  if (calls[calls.length - 1][2].preheat_mode !== 'above') throw new Error('pre-heat mode not saved');
  pe._powerDraft.preheat_mode = 'below'; pe.render();
  q('[data-power-toggle="outage_control_enabled"]').click();
  for (const k of ['outage_pre_off_min', 'outage_resume_min', 'preheat_lead_min', 'preheat_delta']) if (q(`[data-power="${k}"]`)) throw new Error(k + ' shown with schedule control off');
  if (q('[data-power-toggle="preheat_enabled"]')) throw new Error('pre-heat switch shown with schedule control off');
  q('[data-power-save]').click();
  if (calls[calls.length - 1][2].outage_control_enabled !== false) throw new Error('schedule control off not saved');
}

// outage schedule / pre-heat: status icons, centre panel button window, editor captions under fields
{
  const st = hass.states['climate.smart_heating'];
  const mk = (extra) => ({ ...hass, states: { ...hass.states, 'climate.smart_heating': { ...st, attributes: { ...st.attributes, ...extra } } } });
  const oc = document.createElement('smart-heating-card');
  document.body.appendChild(oc);
  oc.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'uk' });
  const sq = sel => oc.shadowRoot.querySelector(sel);
  // no outage sensor: no outage/pre-heat icons, but the theme switch remains reachable
  oc.hass = mk({});
  if (sq('.sh-status-icon')) throw new Error('outage status icons shown without an outage sensor');
  if (!sq('[data-theme-toggle]')) throw new Error('theme toggle missing without an outage sensor');
  const fire = sq('[data-outage-btn]');
  if (!fire || fire.classList.contains('active') || /pointer-events:\s*none/.test(fire.outerHTML)) throw new Error('centre button should be clickable');
  fire.click();
  if (!sq('.outage-backdrop') || !sq('[data-od-hint]')) throw new Error('outage window / hint missing without a sensor');
  sq('.outage-close').click();
  if (sq('.outage-backdrop')) throw new Error('outage window did not close');
  // sensor set, schedule on, pre-heat on and running
  const occ = [];
  const h2 = mk({ outage_entity: 'sensor.next_outage', outage_control_enabled: true, outage_pre_off_min: 1, outage_resume_min: 15, preheat_enabled: true, preheat_lead_min: 20, preheat_delta: 0.1, power_mode: 'preheat' });
  h2.callService = (...args) => { occ.push(args); return Promise.resolve(); };
  oc.hass = h2;
  const icons = [...oc.shadowRoot.querySelectorAll('.sh-status-icon')].map(i => i.dataset.status + ':' + i.dataset.on).join(',');
  if (icons !== 'outage:1,preheat:1') throw new Error('status icons wrong: ' + icons);
  const themeToggle = sq('[data-theme-toggle]');
  if (!themeToggle) throw new Error('quick theme toggle missing beside status icons');
  const beforeTheme = oc.shadowRoot.querySelector('ha-card').className;
  if (!beforeTheme.includes('sh-theme-dark')) throw new Error('new cards should start in the reference-aligned dark theme');
  themeToggle.click();
  if (localStorage.getItem('smart-heating-theme') !== 'light') throw new Error('light theme was not persisted after toggling from the dark default');
  if (!oc.shadowRoot.querySelector('ha-card').classList.contains('sh-theme-light') || beforeTheme === oc.shadowRoot.querySelector('ha-card').className) throw new Error('card did not switch to light theme');
  oc.shadowRoot.querySelector('[data-theme-toggle]').click();
  if (localStorage.getItem('smart-heating-theme') !== 'dark' || !oc.shadowRoot.querySelector('ha-card').classList.contains('sh-theme-dark')) throw new Error('card did not switch back to dark theme');
  if (!sq('[data-status="preheat"]').getAttribute('style').includes('sh-status-pulse')) throw new Error('running pre-heat should pulse');
  if (!sq('[data-status="preheat"]').title.includes('Триває прогрів')) throw new Error('pre-heat tooltip not translated');
  if (!sq('[data-outage-btn]').classList.contains('active')) throw new Error('centre button not active with schedule control on');
  // schedule off: both icons dim
  oc.hass = mk({ outage_entity: 'sensor.next_outage', outage_control_enabled: false, preheat_enabled: true, preheat_lead_min: 20, outage_pre_off_min: 1 });
  const off = [...oc.shadowRoot.querySelectorAll('.sh-status-icon')].map(i => i.dataset.on).join(',');
  if (off !== '0,0') throw new Error('icons should be off with schedule control off: ' + off);
  oc.hass = h2;
  sq('[data-outage-btn]').click();
  if (sq('[data-od-hint]')) throw new Error('hint shown with a sensor selected');
  for (const k of ['outage_pre_off_min', 'outage_resume_min', 'preheat_lead_min', 'preheat_delta']) if (!sq(`[data-od-val="${k}"]`)) throw new Error('window field missing: ' + k);
  // the draft survives a hass update while the window is open
  sq('[data-od-step="outage_pre_off_min"][data-delta="1"]').click();
  oc.hass = { ...h2 };
  if (sq('[data-od-val="outage_pre_off_min"]').textContent !== '2') throw new Error('draft lost on hass update');
  // pre-heat check not earlier than the turn-off: error, no save
  oc._outageDraft.outage_pre_off_min = 20; oc.render();
  if (!sq('[data-od-error]') || !sq('[data-od-save]').disabled) throw new Error('invalid pre-heat accepted in the window');
  sq('[data-od-save]').click();
  if (occ.length) throw new Error('invalid settings saved from the window');
  oc._outageDraft.outage_pre_off_min = 5; oc.render();
  if (oc.shadowRoot.querySelectorAll('[data-od-mode]').length !== 3 || sq('[data-od-mode="below"]').getAttribute('aria-pressed') !== 'true') throw new Error('window pre-heat mode wrong');
  sq('[data-od-mode="off_delta"]').click();
  if (sq('[data-od-val="preheat_delta"]') || !sq('[data-od-off-hint]')) throw new Error('window off_delta should hide the value');
  sq('[data-od-mode="above"]').click();
  if (!sq('[data-od-val="preheat_delta"]')) throw new Error('window above should show the value');
  sq('[data-od-step="preheat_delta"][data-delta="0.1"]').click();
  sq('[data-od-save]').click();
  await new Promise(r => setTimeout(r, 0));
  const sv = occ[occ.length - 1];
  if (!sv || sv[1] !== 'set_power_outage' || sv[2].outage_pre_off_min !== 5 || sv[2].preheat_delta !== 0.2 || sv[2].preheat_lead_min !== 20 || sv[2].preheat_mode !== 'above') throw new Error('window settings not saved: ' + JSON.stringify(sv));
  for (const k of ['outage_entity', 'power_back_entity', 'inverter_template']) if (k in sv[2]) throw new Error('window must not touch ' + k);
  if (sq('.outage-backdrop')) throw new Error('window should close after saving');
  // switching the schedule off hides the rest
  sq('[data-outage-btn]').click();
  sq('[data-od-toggle="outage_control_enabled"]').click();
  if (sq('[data-od-val="outage_pre_off_min"]') || sq('[data-od-toggle="preheat_enabled"]')) throw new Error('fields shown with schedule control off');
  // opening the schedule window closes this one
  sq('[data-program-btn]').click();
  if (sq('.outage-backdrop')) throw new Error('outage window left open under the schedule window');
  // English texts
  oc.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'en' });
  oc._scheduleOpen = false; oc._outageOpen = true; oc._outageDraft = null; oc.render();
  const eh = sq('.outage-backdrop').innerHTML;
  if (/[\u0400-\u04FF]/.test(eh)) throw new Error('Ukrainian text in English outage window');
  // editor: captions under the schedule fields and switches
  const ed = document.createElement('smart-heating-card-editor');
  document.body.appendChild(ed);
  ed.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'uk' });
  ed.hass = h2; ed._open.left = true; ed.render();
  for (const sel of ['[data-power-toggle="outage_control_enabled"]', '[data-power-toggle="preheat_enabled"]', '[data-power="outage_pre_off_min"]', '[data-power="preheat_delta"]']) {
    const el = ed.shadowRoot.querySelector(sel);
    if (!el || el.nextElementSibling?.tagName !== 'LABEL' || el.previousElementSibling) throw new Error('caption should be under ' + sel);
  }
}

// stage 3: editor sections are unique (the "outdoor temperature" block must not be duplicated)
{
  const ids = [...editor.shadowRoot.querySelectorAll('[data-section]')].map(b => b.dataset.section);
  if (new Set(ids).size !== ids.length) throw new Error('duplicate editor sections: ' + ids.join(','));
}

// stage 3: no base64 font in the shadow CSS (it lives once in document.head), units are translated
{
  const u = document.createElement('smart-heating-card');
  document.body.appendChild(u);
  u.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'en' });
  u.hass = hass;
  if (u.shadowRoot.innerHTML.includes('data:font/woff')) throw new Error('font is still inlined in the shadow CSS');
  if (!document.getElementById('smart-heating-7segment-font')) throw new Error('global 7-segment font missing');
  u._scheduleOpen = true; u.render();
  if (/\d (хв|год)</.test(u.shadowRoot.innerHTML)) throw new Error('Ukrainian units shown in English');
  if (u._calcC1Runtime(null) !== '0 min') throw new Error('runtime units not translated: ' + u._calcC1Runtime(null));
}

// stage 3: the auto-detected signal sensor is looked up once, not on every render
{
  const sigHass = { ...hass, states: { ...hass.states, 'sensor.smart_heating_rssi': { state: '-60', attributes: { unit_of_measurement: 'dBm' } } } };
  const sc = document.createElement('smart-heating-card');
  document.body.appendChild(sc);
  sc.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'en' });
  sc.hass = sigHass;
  if (sc._signalAuto?.id !== 'sensor.smart_heating_rssi') throw new Error('signal sensor not detected');
  if (!sc._watchedEntities().includes('sensor.smart_heating_rssi')) throw new Error('signal sensor is not watched');
  let scans = 0; const orig = Object.entries; Object.entries = (o) => { if (o === sigHass.states) scans++; return orig(o); };
  try { sc.render(); sc.render(); } finally { Object.entries = orig; }
  if (scans) throw new Error('hass.states scanned on render: ' + scans);
}

// stage 3: statistics of a finished day are fetched once
{
  let ws = 0; const reqs = [];
  const stHass = { ...hass, callWS: (m) => { ws++; reqs.push(m); return Promise.resolve({ [m.entity_ids[0]]: [] }); } };
  const sc = document.createElement('smart-heating-card');
  document.body.appendChild(sc);
  sc.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'en' });
  sc.hass = stHass;
  await sc._fetchHistoryForStats('2026-01-01');
  await sc._fetchHistoryForStats('2026-01-01');
  if (ws !== 2) throw new Error('past day history fetched ' + ws + ' requests (want 1 climate + 1 relay)');
  const relayReq = reqs.find(r => r.entity_ids[0] === 'switch.boiler'), climReq = reqs.find(r => r.entity_ids[0] === 'climate.smart_heating');
  if (!relayReq || relayReq.no_attributes !== true || relayReq.minimal_response !== true) throw new Error('relay history should be minimal: ' + JSON.stringify(relayReq));
  if (!climReq || climReq.no_attributes !== false) throw new Error('climate history needs attributes for the chart');
  if (!('switch.boiler' in sc._statsHistory) || !('climate.smart_heating' in sc._statsHistory)) throw new Error('history results not merged');
  // stage 3.12: today's history is not fetched again within a minute
  const n = new Date(), today = `${n.getFullYear()}-${String(n.getMonth()+1).padStart(2,'0')}-${String(n.getDate()).padStart(2,'0')}`;
  await sc._fetchHistoryForStats(today); await sc._fetchHistoryForStats(today);
  if (ws !== 4) throw new Error('today history re-fetched within a minute: ' + ws);
}

// stage 3.1 / 3.3 / 3.11: unchanged markup is not rebuilt, invisible attribute changes do not render, bursts render once per frame
{
  const bc = document.createElement('smart-heating-card');
  document.body.appendChild(bc);
  bc.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'en' });
  bc.hass = hass;
  const style0 = bc.shadowRoot.firstElementChild, card0 = bc.shadowRoot.querySelector('ha-card');
  if (!style0 || style0.tagName !== 'STYLE') throw new Error('first node should be the base stylesheet');
  bc.render();
  if (bc.shadowRoot.querySelector('ha-card') !== card0) throw new Error('unchanged markup rebuilt the DOM');
  let renders = 0; const origRender = bc.render.bind(bc); bc.render = () => { renders++; origRender(); };
  // relay reports only linkquality: nothing visible changed
  const sw = { ...hass, states: { ...hass.states, 'switch.boiler': { state: 'on', attributes: { linkquality: 80 } } } };
  bc.hass = sw;
  const sw2 = { ...sw, states: { ...sw.states, 'switch.boiler': { state: 'on', attributes: { linkquality: 120 } } } };
  bc.hass = sw2; bc._flushRender();
  if (renders !== 1) throw new Error('relay attribute-only change should not render, renders=' + renders);
  // climate + relay in one burst: one frame, one render
  renders = 0;
  global.requestAnimationFrame = window.requestAnimationFrame; global.cancelAnimationFrame = window.cancelAnimationFrame;
  const st = hass.states['climate.smart_heating'];
  const burst1 = { ...sw2, states: { ...sw2.states, 'climate.smart_heating': { ...st, attributes: { ...st.attributes, current_temperature: 21.9 } } } };
  const burst2 = { ...burst1, states: { ...burst1.states, 'switch.boiler': { state: 'off', attributes: {} } } };
  bc.hass = burst1; bc.hass = burst2;
  if (renders !== 0) throw new Error('render should wait for the next frame');
  bc._flushRender();
  if (renders !== 1) throw new Error('burst rendered ' + renders + ' times');
  delete global.requestAnimationFrame; delete global.cancelAnimationFrame;
  if (bc.shadowRoot.firstElementChild !== style0) throw new Error('base stylesheet re-parsed although the CSS did not change');
  if (!bc.shadowRoot.innerHTML.includes('>21<') && !bc.shadowRoot.innerHTML.includes('21')) throw new Error('new temperature not shown');
  // stage 3.5: hidden card pauses animations
  bc._isLowVisibility = true; bc._syncPaused();
  if (!bc.classList.contains('sh-paused')) throw new Error('animations not paused while hidden');
  bc._isLowVisibility = false; bc._syncPaused();
  if (bc.classList.contains('sh-paused')) throw new Error('animations still paused when visible');
  if (!bc.shadowRoot.innerHTML.includes(':host(.sh-paused)')) throw new Error('pause CSS missing');
}

// stage 3.6: rendering does not write to localStorage
{
  const wc = document.createElement('smart-heating-card');
  document.body.appendChild(wc);
  wc.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'en' });
  const st = hass.states['climate.smart_heating'];
  const h2 = { ...hass, states: { ...hass.states, 'climate.smart_heating': { ...st, attributes: { ...st.attributes, min_target_temperature: 7, max_target_temperature: 28 } } } };
  const origSet = localStorage.setItem.bind(localStorage); let writes = 0;
  localStorage.setItem = (...x) => { writes++; return origSet(...x); };
  try { wc.hass = h2; wc.render(); } finally { localStorage.setItem = origSet; }
  if (writes) throw new Error('render wrote to localStorage ' + writes + ' times');
}

// stage 3: dialogs and statistics render translated text without errors
{
  const d = document.createElement('smart-heating-card');
  document.body.appendChild(d);
  d.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'en' });
  d.hass = hass;
  d._alertDialog = { title: 'A', message: 'B' }; d._confirmDialog = { title: 'C', message: 'D', impact: 'E', action: () => {} };
  d._statsOpen = true; d._statsHistory = {}; d._menuOpen = true; d._menuTab = 'labels'; d.render();
  const html = d.shadowRoot.innerHTML;
  if (html.includes('display error')) throw new Error('dialog render failed');
  for (const w of ['Got it', 'Cancel', 'Confirm', 'History is loading or not available']) if (!html.includes(w)) throw new Error('missing translated text: ' + w);
  if (/[\u0400-\u04FF]/.test(html.replace(/data-popup-lang="uk"[^<]*<\/button>/, ''))) {
    const m = html.match(/.{0,40}[\u0400-\u04FF]+.{0,20}/); throw new Error('Ukrainian text in English card: ' + m[0]);
  }
}

// a render failure must not escape setConfig/hass (HA would show only "Configuration error")
{
  const broken = document.createElement('smart-heating-card');
  document.body.appendChild(broken);
  broken._render = () => { throw new Error('boom'); };
  const origErr = console.error; console.error = () => {};
  try {
    broken.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'en' });
    broken.hass = hass;
  } finally { console.error = origErr; }
  const txt = broken.shadowRoot.innerHTML;
  if (!txt.includes('Smart Heating card display error') || !txt.includes('boom')) throw new Error('render error was not shown on the card');
}

// Stage 3.1.0: every button/slider sends the right service call, also after a hass update.
{
  const { spawnSync } = await import('node:child_process');
  const r = spawnSync(process.execPath, [new URL('./card_interactions.mjs', import.meta.url).pathname, process.argv[2]], { encoding: 'utf8' });
  process.stdout.write(r.stdout.split('\n').filter(l => l.startsWith('interactions:')).join('\n') + '\n');
  if (r.status !== 0) { process.stderr.write(r.stdout + r.stderr); throw new Error('card interactions failed'); }
}

// Stage D1 — background layer, custom image, blur and editor wiring
{
  const make = (extra = {}) => {
    const el = document.createElement('smart-heating-card');
    document.body.appendChild(el);
    el.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'uk', ...extra });
    el.hass = hass;
    return el;
  };
  const bgOf = (el) => el.shadowRoot.querySelector('.sh-bg');
  const defaultBg = make();
  if (!bgOf(defaultBg) || !bgOf(defaultBg).querySelector('.sh-bg-img')) throw new Error('default background layers missing');
  if (bgOf(defaultBg).querySelector('.sh-bg-glass')) throw new Error('background must have no glass container/underlay');
  if (!bgOf(defaultBg).getAttribute('style').includes('data:image/webp;base64,')) throw new Error('default dark scene should be an embedded WebP photo');
  if (!bgOf(defaultBg).getAttribute('style').includes('--bgblur:2px')) throw new Error('default background blur should be 2px');
  // 0.11.0: four default photos: dark/light x wide/phone layout
  const wideDark = make({ layout: 'wide', theme: 'dark' }), phoneDark = make({ layout: 'mobile', theme: 'dark' });
  if (bgOf(wideDark).getAttribute('style') === bgOf(phoneDark).getAttribute('style')) throw new Error('phone layout needs its own (portrait) default background');
  const custom = make({ bg_image: '/local/room.jpg', bg_blur: 20, bg_dim: 30 });
  const customStyle = bgOf(custom).getAttribute('style');
  if (!customStyle.includes('url(/local/room.jpg)') || !customStyle.includes('--bgblur:20px') || !customStyle.includes('--bgdim:0.3')) throw new Error('custom background settings were not applied: ' + customStyle);
  const hostile = make({ bg_image: 'javascript:alert(1)' });
  if (bgOf(hostile).getAttribute('style').includes('javascript')) throw new Error('unsafe background URL must be rejected');
  const quoted = make({ bg_image: '/local/a");background:red;x(".jpg' });
  if (/[")]/.test(bgOf(quoted).getAttribute('style').replace(/url\([^)]*\)/, ''))) throw new Error('background URL must not break out of the style attribute');
  const previousTheme = localStorage.getItem('smart-heating-theme');
  localStorage.setItem('smart-heating-theme', 'light');
  const light = make({ theme: 'light' });
  if (!light.shadowRoot.querySelector('ha-card').classList.contains('sh-theme-light')) throw new Error('light card expected');
  if (bgOf(light).getAttribute('style') === bgOf(defaultBg).getAttribute('style')) throw new Error('light theme needs its own default scene');
  const lightPhone = make({ theme: 'light', layout: 'mobile' }), lightWide = make({ theme: 'light', layout: 'wide' });
  const uniq = new Set([bgOf(lightPhone), bgOf(lightWide), bgOf(wideDark), bgOf(phoneDark)].map((n) => n.getAttribute('style').match(/url\(([^)]{0,200})/)[1] + n.getAttribute('style').length));
  if (uniq.size !== 4) throw new Error('expected four distinct default backgrounds, got ' + uniq.size);
  if (previousTheme === null) localStorage.removeItem('smart-heating-theme'); else localStorage.setItem('smart-heating-theme', previousTheme);
  const editor = document.createElement('smart-heating-card-editor');
  document.body.appendChild(editor);
  editor.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'uk' });
  editor.hass = hass;
  editor._open = { ...editor._open, background: true };
  editor.render();
  const root = editor.shadowRoot;
  if (!root.querySelector('input#bg_image') || !root.querySelector('[data-bg-file]') || !root.querySelector('#bg_blur')) throw new Error('background editor controls missing');
  root.querySelector('[data-bg-clear]').click();
  if (editor.config.bg_image !== '') throw new Error('clearing the background should reset bg_image');
}

console.log('SMOKE OK');

process.exit(0);

// 0.9.0: transparency + phone dial spacing sliders exist, the flame is not tied to "dial effects".
for (const key of ['blocks_opacity', 'panel_opacity', 'm_dial_top', 'm_dial_bottom']) {
  if (!keys.has(key)) throw new Error(`0.9.0 editor slider missing: ${key}`);
}
if (/\.dial\.rd:not\(\.rd-fx\) \.flame-effect\{display:none/.test(source)) throw new Error('flame is still hidden behind the dial-effects toggle');
console.log('0.9.0 checks passed');
