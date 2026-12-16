// 0.9.3: every slider and −/+ pair, in the visual editor and in the card settings.
// Editor: each slider must show the value stored in the config (not 1 − value), −/+ must
// add up on quick taps, ↺ must restore the default, and HA handing the config back must not
// move a slider. Card: quick −/+ taps in Settings and in the schedule window must add up
// before Home Assistant confirms the value.
import fs from 'node:fs';
import { JSDOM } from 'jsdom';
const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'https://localhost/', pretendToBeVisual: true });
const { window } = dom;
for (const k of ['window','document','HTMLElement','customElements','CustomEvent','Event','localStorage','setInterval','clearInterval','MutationObserver','requestAnimationFrame','cancelAnimationFrame']) global[k] = k === 'window' ? window : window[k];
globalThis.SH_SEND_DELAY_MS = 0; // these tests check the service call of each tap; tests/perf_debounce.mjs checks the delay
(0, eval)(fs.readFileSync(process.argv[2], 'utf8'));
const wait = ms => new Promise(r => setTimeout(r, ms));
let checks = 0; const ok = () => { checks++; };
const fail = m => { throw new Error(m); };
const ENTITY = 'climate.smart_heating';

// ---------- editor ----------
const ed = document.createElement('smart-heating-card-editor');
document.body.appendChild(ed);
let cfg = null, emits = 0;
ed.addEventListener('config-changed', e => { emits++; cfg = e.detail.config; ed.setConfig(cfg); });
ed.setConfig({ entity: ENTITY, card_radius: 20, blocks_opacity: 0.7, panel_opacity: 1, lb_width: 30 });
ed.hass = { states: { [ENTITY]: { state: 'heat', attributes: {} } }, locale: { language: 'uk' } };
ed._open = { general: true, background: true, layout: true, left: true, center: true, right: true, panel: true, appearance: true };
ed.render();
const R = () => ed.shadowRoot;
const sliders = [...R().querySelectorAll('input[type=range]')];
if (sliders.length < 50) fail('editor: too few sliders rendered: ' + sliders.length);
if (R().getElementById('card_radius').value !== '20') fail('card_radius should show 20, got ' + R().getElementById('card_radius').value); ok();
if (R().getElementById('lb_width').value !== '30') fail('lb_width should show 30'); ok();
if (R().getElementById('blocks_opacity').value !== '65') fail('blocks opacity 0.7 should show 65 % transparency, got ' + R().getElementById('blocks_opacity').value); ok();
if (R().getElementById('panel_opacity').value !== '50') fail('panel opacity 1 (the usual glass) should show 50 %'); ok();
// every slider shows its configured or default value, inside its range
for (const sl of sliders) {
  const v = Number(sl.value), min = Number(sl.min), max = Number(sl.max);
  if (!(v >= min && v <= max)) fail(`slider ${sl.id} value ${v} outside ${min}..${max}`);
  if (sl.dataset.invert !== '1' && Number(sl.dataset.default) !== Number(Number(sl.dataset.default).toFixed(6))) fail('bad default on ' + sl.id);
}
ok();
const tap = async (key, dir, n = 1) => { for (let i = 0; i < n; i++) { const b = [...R().querySelectorAll(`[data-step="${key}"]`)][dir > 0 ? 1 : 0]; b.click(); await wait(5); } };
await tap('card_radius', 1, 3);
if (cfg.card_radius !== 23) fail('3 quick + on card_radius should give 23, got ' + cfg.card_radius); ok();
if (R().getElementById('card_radius').value !== '23') fail('card_radius slider should show 23'); ok();
if (R().getElementById('card_radius-value').textContent !== '23px') fail('card_radius readout wrong: ' + R().getElementById('card_radius-value').textContent); ok();
await tap('card_radius', -1, 5);
if (cfg.card_radius !== 18) fail('5 − should give 18, got ' + cfg.card_radius); ok();
const s0 = Number(R().getElementById('climate_s').value);
await tap('climate_s', 1, 2);
if (Math.abs(cfg.climate_s - (s0 + 0.02)) > 1e-9) fail(`size + twice from ${s0} should give ${s0 + 0.02}, got ` + cfg.climate_s); ok();
await tap('blocks_opacity', 1, 2);
if (Math.abs(cfg.blocks_opacity - 0.66) > 1e-9) fail('transparency +2 % should store opacity 0.66, got ' + cfg.blocks_opacity); ok();
// 0.10.1: the opacity sliders reach fully opaque (0 %) and fully transparent (100 %); 50 % is the usual glass
for (const key of ['blocks_opacity', 'panel_opacity']) {
  for (const [shown, stored] of [['0', 2], ['50', 1], ['100', 0]]) {
    const el = R().getElementById(key); el.value = shown; el.dispatchEvent(new window.Event('change', { bubbles: true })); await wait(5);
    if (cfg[key] !== stored) fail(`${key}: slider ${shown} % should store ${stored}, got ${cfg[key]}`); ok();
    if (R().getElementById(key).value !== shown) fail(`${key}: slider should keep showing ${shown} %`); ok();
  }
}
// drag: input is lazy, release commits; HA's echo of the same config must not rebuild the editor
const rr = R().getElementById('row_offset_y'); const before = R().firstChild;
rr.value = '12.5'; rr.dispatchEvent(new window.Event('input', { bubbles: true })); await wait(160);
if (cfg.row_offset_y !== 12.5) fail('dragged value not sent, got ' + cfg.row_offset_y); ok();
if (R().firstChild !== before) fail('editor was rebuilt while a slider was moved'); ok();
rr.dispatchEvent(new window.Event('change', { bubbles: true })); await wait(5);
if (R().getElementById('row_offset_y').value !== '12.5') fail('slider jumped after release'); ok();
// reset
R().querySelector('[data-reset="card_radius"]').click(); await wait(5);
if (cfg.card_radius !== SH_DEFAULTS_CARD_RADIUS()) fail('reset should restore default card radius, got ' + cfg.card_radius); ok();
function SH_DEFAULTS_CARD_RADIUS() { return Number(R().getElementById('card_radius').dataset.default); }
// toggles still re-render
const tg = R().querySelector('[data-visibility-toggle="heat_visible"]'); tg.click(); await wait(5);
if (cfg.heat_visible !== false || R().querySelector('[data-visibility-toggle="heat_visible"]').classList.contains('on')) fail('toggle did not switch off'); ok();

// ---------- card settings ----------
let attrs = { current_temperature: 21, temperature: 22, min_temp: 5, max_temp: 35, eco_temperature: 18, hysteresis_on: 0.3, hysteresis_off: 0.2, relay_timeout: 15, min_target_temperature: 10, max_target_temperature: 30, temp_step: 0.5 };
const calls = [];
const mk = () => ({ states: { [ENTITY]: { state: 'heat', attributes: { ...attrs } } }, locale: { language: 'en' }, language: 'en', callService: (...a) => { calls.push(a); return Promise.resolve(); }, callWS: () => Promise.resolve({}), callApi: () => Promise.resolve([]) });
const card = document.createElement('smart-heating-card'); document.body.appendChild(card);
card.setConfig({ type: 'custom:smart-heating-card', entity: ENTITY, language: 'en' }); card.hass = mk(); await wait(40);
const $ = s => card.shadowRoot.querySelector(s);
const last = svc => calls.filter(c => c[1] === svc).pop()?.[2];
card._menuOpen = true; card._menuTab = 'hysteresis'; card.render(); await wait(20);
for (let i = 0; i < 3; i++) { $('[data-hyst-step="on"][data-step="0.1"]').click(); await wait(2); }
if (last('set_hysteresis').hysteresis_on !== 0.6) fail('3 quick + on hysteresis should send 0.6, got ' + last('set_hysteresis').hysteresis_on); ok();
if ($('[data-hyst-val="on"]').textContent !== '0.6 °C' || $('[data-hyst-slider="on"]').value !== '0.6') fail('hysteresis readout/slider not updated at once'); ok();
card.hass = mk(); await wait(40); // an unrelated update before HA confirms must not roll the value back
if ($('[data-hyst-slider="on"]').value !== '0.6') fail('hysteresis rolled back before confirmation'); ok();
for (let i = 0; i < 4; i++) { $('[data-relay-timeout-btn][data-step="1"]').click(); await wait(2); }
if (last('set_relay_timeout').timeout !== 19) fail('4 quick + on relay timeout should send 19'); ok();
for (let i = 0; i < 2; i++) { $('[data-max-target-btn][data-step="-0.5"]').click(); await wait(2); }
if (last('set_max_target_temperature').temperature !== 29) fail('2 quick − on max target should send 29'); ok();
for (let i = 0; i < 3; i++) { $('[data-temp-step-btn][data-step="0.1"]').click(); await wait(2); }
if (last('set_temp_step').step !== 0.8) fail('3 quick + on temp step should send 0.8'); ok();
if ($('.adjust button[data-delta]:last-child').dataset.delta !== '0.8') fail('dial −/+ did not pick up the new step'); ok();
// touch scroll over a slider (pointercancel) must not freeze the card
$('[data-hyst-slider="off"]').dispatchEvent(new window.Event('pointerdown', { bubbles: true }));
$('[data-hyst-slider="off"]').dispatchEvent(new window.Event('pointercancel', { bubbles: true }));
attrs.current_temperature = 23.4; card.hass = mk(); await wait(40);
if (!card.shadowRoot.innerHTML.includes('23')) fail('card stopped updating after a cancelled slider touch'); ok();
attrs = { ...attrs, hysteresis_on: 0.6, relay_timeout: 19, max_target_temperature: 29, temp_step: 0.8 };
card.hass = mk(); await wait(40);
card._menuOpen = false; card._scheduleOpen = true; card.render(); await wait(20);
const plus = () => [...card.shadowRoot.querySelectorAll('[data-target-temp-step]')].find(b => Number(b.dataset.targetTempStep) > 0);
calls.length = 0;
for (let i = 0; i < 3; i++) { plus().click(); await wait(2); }
const temps = calls.filter(c => c[1] === 'set_temperature').map(c => c[2].temperature);
if (temps.join() !== '22.8,23.6,24.4') fail('schedule target + taps should add up, got ' + temps.join()); ok();
for (let i = 0; i < 3; i++) { $('[data-eco-temp-step="0.1"]').click(); await wait(2); }
if (last('set_eco_temperature').temperature !== 18.3) fail('3 quick eco + should send 18.3, got ' + last('set_eco_temperature').temperature); ok();
// 0.10.1: stored 0..1 keeps the old glass look, above 1 a solid fill grows to fully opaque
for (const [v, o, s] of [[0, 0, 0], [0.5, 0.5, 0], [1, 1, 0], [1.5, 1, 0.5], [2, 1, 1], [9, 1, 1]]) {
  card.setConfig({ type: 'custom:smart-heating-card', entity: ENTITY, language: 'en', blocks_opacity: v, panel_opacity: v });
  card.hass = mk(); card.render(); await wait(20);
  const st = card.shadowRoot.querySelector('ha-card').getAttribute('style') || '';
  const b = st.match(/--blk-o:([0-9.]+);--blk-solid:([0-9.]+)/), p = st.match(/--pnl-o:([0-9.]+);--pnl-solid:([0-9.]+)/);
  if (!b || Number(b[1]) !== o || Number(b[2]) !== s) fail(`blocks_opacity ${v} should give --blk-o ${o} / --blk-solid ${s}, got ${b && b.slice(1)}`); ok();
  if (!p || Number(p[1]) !== o || Number(p[2]) !== s) fail(`panel_opacity ${v} should give --pnl-o ${o} / --pnl-solid ${s}, got ${p && p.slice(1)}`); ok();
}
console.log(`controls regression: ${checks} checks OK`);
console.log('CONTROLS OK');
process.exit(0);
