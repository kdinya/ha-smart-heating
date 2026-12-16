// Stage 3.1.0: safety net for the render refactor (3.1.1-3.1.5).
// Clicks every screen button, panel button, modal control and menu control and
// checks the exact Home Assistant service call it sends. Each control is also
// clicked again after a `hass` update, so a handler that keeps values from an
// older render (stale closure) fails here instead of on the user's tablet.
// Also prints a baseline: render time and DOM mutations per `hass` update.
import fs from 'node:fs';
import { JSDOM } from 'jsdom';

const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'https://localhost/', pretendToBeVisual: true });
const { window } = dom;
for (const k of ['window', 'document', 'HTMLElement', 'customElements', 'CustomEvent', 'Event', 'localStorage', 'setInterval', 'clearInterval', 'MutationObserver', 'requestAnimationFrame', 'cancelAnimationFrame']) {
  global[k] = k === 'window' ? window : window[k];
}
globalThis.SH_SEND_DELAY_MS = 0; // these tests check the service call of each tap; tests/perf_debounce.mjs checks the delay
(0, eval)(fs.readFileSync(process.argv[2], 'utf8'));

const ENTITY = 'climate.smart_heating';
const calls = [];
const baseAttrs = {
  current_temperature: 21.4, temperature: 22, humidity: 47.5, heating: true, hvac_action: 'heating',
  min_temp: 5, max_temp: 35, target_temp_step: 0.5, eco_temperature: 18,
  hysteresis_on: 0.3, hysteresis_off: 0.2, relay_timeout: 15, min_target_temperature: 10, max_target_temperature: 30, temp_step: 0.5,
  switch_1: 'switch.boiler', switch_2: 'switch.programmer', contact_1_enabled: true, contact_2_enabled: true,
  contact_1_state: true, contact_2_state: false,
  outage_entity: 'sensor.next_outage', outage_control_enabled: true, outage_pre_off_min: 1, outage_resume_min: 15,
  preheat_enabled: false, preheat_lead_min: 20, preheat_delta: 0.1,
};
let attrs = { ...baseAttrs };
let hvac = 'heat';
const mkHass = () => ({
  states: {
    [ENTITY]: { state: hvac, attributes: { ...attrs } },
    'switch.boiler': { state: 'on', attributes: {} },
    'switch.programmer': { state: 'off', attributes: {} },
  },
  locale: { language: 'en' }, language: 'en',
  callService: (...args) => { calls.push(args); return Promise.resolve(); },
  callWS: () => Promise.resolve({}), callApi: () => Promise.resolve([]),
});

const flush = () => new Promise(r => setTimeout(r, 40));
const card = document.createElement('smart-heating-card');
document.body.appendChild(card);
card.setConfig({ type: 'custom:smart-heating-card', entity: ENTITY, language: 'en' });
card.hass = mkHass();
await flush();
const $ = sel => card.shadowRoot.querySelector(sel);
const $$ = sel => [...card.shadowRoot.querySelectorAll(sel)];
const update = async patch => { Object.assign(attrs, patch); card.hass = mkHass(); await flush(); };
const click = async sel => {
  const el = typeof sel === 'string' ? $(sel) : sel;
  if (!el) throw new Error(`control missing: ${sel}`);
  el.dispatchEvent(new window.MouseEvent('click', { bubbles: true, composed: true }));
  await flush();
};
const change = async (sel, value) => {
  const el = $(sel);
  if (!el) throw new Error(`control missing: ${sel}`);
  el.value = String(value);
  el.dispatchEvent(new window.Event('input', { bubbles: true }));
  el.dispatchEvent(new window.Event('change', { bubbles: true }));
  await flush();
};
const take = () => calls.splice(0, calls.length);
const expectCall = (label, domain, service, data) => {
  const got = take();
  const hit = got.find(([d, s, p]) => d === domain && s === service && Object.entries(data).every(([k, v]) => JSON.stringify(p?.[k]) === JSON.stringify(v)));
  if (!hit) throw new Error(`${label}: expected ${domain}.${service} ${JSON.stringify(data)}, got ${JSON.stringify(got)}`);
};
const expectNone = label => { const got = take(); if (got.length) throw new Error(`${label}: unexpected calls ${JSON.stringify(got)}`); };
let checked = 0;
const ok = () => { checked += 1; };

// ---- theme toggle: update theme tokens in place so CSS transitions can run ----
{
  const dialBefore = $('.dial');
  const toggleBefore = $('[data-theme-toggle]');
  if (!toggleBefore) throw new Error('theme toggle missing');
  await click(toggleBefore);
  if (!$('ha-card').classList.contains('sh-theme-light')) throw new Error('theme toggle did not apply light theme');
  card.render();
  if ($('.dial') !== dialBefore || $('[data-theme-toggle]') !== toggleBefore) throw new Error('theme toggle rebuilt the card DOM instead of transitioning in place');
  if (toggleBefore.getAttribute('aria-label') !== 'Switch to dark theme') throw new Error('theme toggle aria label was not updated');
  if (localStorage.getItem('smart-heating-theme') !== 'light') throw new Error('theme choice was not saved in browser storage');
  await click(toggleBefore);
  if (!$('ha-card').classList.contains('sh-theme-dark')) throw new Error('theme toggle did not return to dark theme');
  if ($('.dial') !== dialBefore || $('[data-theme-toggle]') !== toggleBefore) throw new Error('theme return rebuilt the card DOM');
  ok();
}

// ---- screen: -/+ ----
await click('.adjust button[data-delta^="-"]'); expectCall('minus', 'climate', 'set_temperature', { entity_id: ENTITY, temperature: 21.5 }); ok();
// 0.8.0: quick taps add up before Home Assistant reports back (−0.5 then +0.5 returns to 22).
await click('.adjust button:not([data-delta^="-"])'); expectCall('plus', 'climate', 'set_temperature', { temperature: 22 }); ok();
await click('.adjust button:not([data-delta^="-"])'); expectCall('plus twice', 'climate', 'set_temperature', { temperature: 22.5 }); ok();
if ($('.target-int').textContent !== '22' || $('.target-dec').textContent !== '.5') throw new Error('pending target not shown on the dial');
await update({ temperature: 24 });
await click('.adjust button:not([data-delta^="-"])'); expectCall('plus after update', 'climate', 'set_temperature', { temperature: 24.5 }); ok();
await update({ temperature: 35 });
await click('.adjust button:not([data-delta^="-"])'); expectNone('plus at max'); ok();
await update({ temperature: 22 });

// ---- bottom panel: power ----
await click('[data-power]'); expectCall('power off', 'climate', 'set_hvac_mode', { entity_id: ENTITY, hvac_mode: 'off' }); ok();
hvac = 'off'; await update({ heating: false, hvac_action: 'off' });
await click('[data-power]'); expectCall('power on after update', 'climate', 'set_hvac_mode', { hvac_mode: 'heat' }); ok();
hvac = 'heat'; await update({ heating: true, hvac_action: 'heating' });

// ---- contact scheme: confirm dialog ----
await click('[data-scheme-toggle="1"]');
if (!$('.confirm-ok')) throw new Error('contact 1: confirm dialog not shown');
await click('.confirm-cancel'); expectNone('contact 1 cancel');
if ($('.confirm-ok')) throw new Error('contact 1: confirm dialog not closed');
await click('[data-scheme-toggle="1"]'); await click('.confirm-ok');
expectCall('contact 1 off', 'smart_heating', 'set_contact', { entity_id: ENTITY, contact_1: false }); ok();
await click('[data-scheme-toggle="2"]'); await click('.confirm-ok');
expectCall('contact 2 off', 'smart_heating', 'set_contact', { contact_2: false }); ok();
await update({ contact_2_enabled: false });
await click('[data-scheme-toggle="2"]'); await click('.confirm-ok');
expectCall('contact 2 on after update', 'smart_heating', 'set_contact', { contact_2: true }); ok();
await update({ contact_2_enabled: true });

// ---- contact alert badge ----
await update({ contact_1_alert: 'Relay 1 does not answer' });
if ($('[data-alert-contact="1"]')) {
  await click('[data-alert-contact="1"]');
  if (!card._alertDialog || !card._alertDialog.message.includes('Relay 1 does not answer')) throw new Error('alert dialog: ' + JSON.stringify(card._alertDialog));
  if (card._confirmDialog) throw new Error('alert badge click must not open the contact confirm');
  await click('.alert-ok'); if (card._alertDialog) throw new Error('alert dialog did not close'); ok();
  expectNone('alert badge');
}
await update({ contact_1_alert: null });

// ---- program / ECO window ----
await click('[data-program-btn]');
if (!card._scheduleOpen) throw new Error('program window did not open');
// ---- modal lock (0.11.0): everything below an open window is hidden from assistive tech, scroll/drag is blocked, Tab stays in the window, Esc closes ----
// 1.1.1: no `inert` (it made tablets re-rasterise the whole card on every open/close); Tab is trapped by the card instead.
{
  const rootEl = card.shadowRoot;
  const base = () => Array.from(rootEl.children).filter((el) => el.tagName !== 'STYLE' && !el.classList.contains('modal-backdrop'));
  if (!base().length || !base().every((el) => el.getAttribute('aria-hidden') === 'true')) throw new Error('content under the open window must be aria-hidden');
  if (base().some((el) => el.hasAttribute('inert'))) throw new Error('inert must not be used (full re-raster on tablets)');
  const back = rootEl.querySelector('.modal-backdrop');
  if (back.getAttribute('aria-modal') !== 'true') throw new Error('window must be marked aria-modal');
  const ev = (type, init) => { const e = new window.Event(type, { bubbles: true, cancelable: true, composed: true }); Object.assign(e, init); return e; };
  const w1 = ev('wheel', { deltaX: 0, deltaY: 40 }); back.dispatchEvent(w1);
  if (!w1.defaultPrevented) throw new Error('wheel outside the window content must not scroll the page behind');
  const t0 = ev('touchstart', { touches: [{ clientX: 10, clientY: 200 }] }); back.dispatchEvent(t0);
  const t1 = ev('touchmove', { touches: [{ clientX: 10, clientY: 120 }] }); back.dispatchEvent(t1);
  if (!t1.defaultPrevented) throw new Error('touch drag on the backdrop must not drag the page behind');
  {
    const focusables = [...back.querySelectorAll('button,input,select,textarea,a[href],[tabindex]:not([tabindex="-1"])')].filter(n => !n.disabled);
    if (focusables.length) {
      rootEl.querySelector('.control.settings')?.focus?.();
      const tab = ev('keydown', { key: 'Tab', shiftKey: false }); back.dispatchEvent(tab);
      if (!tab.defaultPrevented) throw new Error('Tab from outside must be pulled into the open window');
    }
  }
  const esc = ev('keydown', { key: 'Escape' }); back.dispatchEvent(esc);
  await new Promise((r) => setTimeout(r, 30));
  if (card._scheduleOpen) throw new Error('Esc must close the top window');
  if (base().some((el) => el.hasAttribute('aria-hidden'))) throw new Error('content must become active again after the window closes');
  const w2 = ev('wheel', { deltaX: 0, deltaY: 40 }); window.dispatchEvent(w2);
  if (w2.defaultPrevented) throw new Error('page scrolling must work again after the window closes');
  await click('[data-program-btn]');
  if (!card._scheduleOpen) throw new Error('program window did not reopen');
  ok();
}
await click('[data-eco-timer="60"]'); expectCall('eco timer', 'smart_heating', 'set_eco_timer', { entity_id: ENTITY, duration: 60 }); ok();
await click('[data-eco-timer="0"]'); expectCall('eco timer off', 'smart_heating', 'set_eco_timer', { duration: 0 }); ok();
await click($$('[data-target-temp-step]').find(b => Number(b.dataset.targetTempStep) > 0));
expectCall('program target +', 'climate', 'set_temperature', { temperature: 22.5 }); ok();
await update({ temperature: 25 });
await click($$('[data-target-temp-step]').find(b => Number(b.dataset.targetTempStep) < 0));
expectCall('program target - after update', 'climate', 'set_temperature', { temperature: 24.5 }); ok();
await update({ temperature: 22 });
await click('[data-eco-temp-step="0.1"]'); expectCall('eco +', 'smart_heating', 'set_eco_temperature', { temperature: 18.1 }); ok();
await update({ eco_temperature: 19 });
await click('[data-eco-temp-step="-0.1"]'); expectCall('eco - after update', 'smart_heating', 'set_eco_temperature', { temperature: 18.9 }); ok();
if ($('.sh-prog-deactivate')) { await click('.sh-prog-deactivate'); expectCall('program off', 'smart_heating', 'set_program', { program: '' }); ok(); }
if ($('.sh-add-prog-btn')) {
  await click('.sh-add-prog-btn'); expectCall('add program', 'smart_heating', 'set_program', { entity_id: ENTITY }); ok();
  const hour = $('[data-hour-toggle]');
  if (hour) { await click(hour); expectCall('hour toggle', 'smart_heating', 'set_program', { entity_id: ENTITY }); ok(); }
  const del = $$('[data-del-prog]').find(b => b.dataset.delProg !== 'P1');
  if (del) { await click(del); expectCall('delete program', 'smart_heating', 'set_program', { entity_id: ENTITY }); ok(); }
}
await click('.schedule-close');
if (card._scheduleOpen) throw new Error('program window did not close');
await click('[data-program-btn]'); await click('.schedule-backdrop');
if (card._scheduleOpen) throw new Error('program window did not close on backdrop'); ok();
expectNone('program window');

// ---- statistics window ----
await click('[data-stats-btn]');
if (!card._statsOpen) throw new Error('statistics did not open');
await click('.stats-day-prev'); if (!card._statsDate) throw new Error('stats previous day not set'); ok();
await click('.stats-close');
if (card._statsOpen) throw new Error('statistics did not close');
expectNone('statistics');

// ---- outage window (centre button) ----
await click('[data-outage-btn]');
if (!card._outageOpen) throw new Error('outage window did not open');
await click('[data-od-step="outage_resume_min"][data-delta^="-"]');
await click('[data-od-toggle="preheat_enabled"]');
expectNone('outage draft edits');
await click('[data-od-save]');
expectCall('outage save', 'smart_heating', 'set_power_outage', { entity_id: ENTITY, outage_control_enabled: true, preheat_enabled: true }); ok();
await flush();
if (card._outageOpen) throw new Error('outage window did not close after save');
await update({ outage_pre_off_min: 5, preheat_enabled: true, preheat_lead_min: 30 });
await click('[data-outage-btn]');
await click('[data-od-save]');
expectCall('outage save uses fresh values', 'smart_heating', 'set_power_outage', { outage_pre_off_min: 5, preheat_enabled: true, preheat_lead_min: 30 }); ok();
await flush();
await click('[data-outage-btn]'); await click('.outage-backdrop');
if (card._outageOpen) throw new Error('outage window did not close on backdrop'); ok();
await click('[data-outage-btn]'); await click('.outage-cancel'); expectNone('outage cancel');
if (card._outageOpen) throw new Error('outage window did not close on cancel');

// ---- settings menu ----
await click('.control.settings');
if (!card._menuOpen) throw new Error('settings menu did not open');
await click('[data-menu-section="hysteresis"]');
await click('[data-hyst-step="on"][data-step="0.1"]'); expectCall('hyst on +', 'smart_heating', 'set_hysteresis', { hysteresis_on: 0.4, hysteresis_off: 0.2 }); ok();
await update({ hysteresis_on: 0.6, hysteresis_off: 0.4 });
await click('[data-hyst-step="off"][data-step="-0.1"]'); expectCall('hyst off - after update', 'smart_heating', 'set_hysteresis', { hysteresis_on: 0.6, hysteresis_off: 0.3 }); ok();
// the off value tapped a moment ago (0.3) is still pending, so the slider must not send the old 0.4 back
await change('[data-hyst-slider="on"]', 1.2); expectCall('hyst slider keeps pending off', 'smart_heating', 'set_hysteresis', { hysteresis_on: 1.2, hysteresis_off: 0.3 }); ok();
await click('[data-relay-timeout-btn][data-step="1"]'); expectCall('relay timeout +', 'smart_heating', 'set_relay_timeout', { timeout: 16 }); ok();
await update({ relay_timeout: 30 });
await click('[data-relay-timeout-btn][data-step="-1"]'); expectCall('relay timeout - after update', 'smart_heating', 'set_relay_timeout', { timeout: 29 }); ok();
await change('[data-relay-timeout-slider]', 40); expectCall('relay timeout slider', 'smart_heating', 'set_relay_timeout', { timeout: 40 }); ok();
for (const [kind, service] of [['min', 'set_min_target_temperature'], ['max', 'set_max_target_temperature']]) {
  const before = take();
  await click(`[data-${kind}-target-btn][data-step="0.5"]`);
  const got = take();
  const hit = got.find(([d, s]) => d === 'smart_heating' && s === service);
  if (!hit) throw new Error(`${kind} target +: no ${service}, got ${JSON.stringify(got)} (before ${JSON.stringify(before)})`);
  await change(`[data-${kind}-target-slider]`, kind === 'min' ? 12 : 28);
  expectCall(`${kind} target slider`, 'smart_heating', service, { temperature: kind === 'min' ? 12 : 28 }); ok(); ok();
}
await click('[data-temp-step-btn][data-step="0.1"]');
{ const got = take(); if (!got.find(([d, s]) => d === 'smart_heating' && s === 'set_temp_step')) throw new Error('temp step +: ' + JSON.stringify(got)); ok(); }
await change('[data-temp-step-slider]', 1); expectCall('temp step slider', 'smart_heating', 'set_temp_step', { step: 1 }); ok();
await click('[data-menu-section="language"]');
await click('[data-popup-lang="uk"]'); if (card._language() !== 'uk') throw new Error('language switch failed'); ok();
await click('[data-popup-lang="en"]');
await click('.modal-close');
if (card._menuOpen) throw new Error('settings menu did not close');
expectNone('menu close');

// ---- baseline (3.1.6 compares against it) ----
const N = 30;
let mutations = 0;
const weight = n => 1 + (n.querySelectorAll ? n.querySelectorAll('*').length : 0);
const mo = new MutationObserver(list => { for (const m of list) { mutations += m.type === 'childList' ? [...m.addedNodes].reduce((t, n) => t + weight(n), 0) : 1; } });
mo.observe(card.shadowRoot, { subtree: true, childList: true, attributes: true, characterData: true });
const t0 = performance.now();
for (let i = 0; i < N; i += 1) { attrs.current_temperature = 20 + (i % 10) / 10; card.hass = mkHass(); await new Promise(r => setTimeout(r, 20)); }
const ms = (performance.now() - t0 - N * 20) / N;
mo.disconnect();
const listeners = (fs.readFileSync(process.argv[2], 'utf8').match(/addEventListener\(/g) || []).length;
console.log(`interactions: ${checked} checks OK | baseline per temperature update: ~${Math.max(0, ms).toFixed(1)} ms, ${(mutations / N).toFixed(0)} DOM nodes changed | addEventListener in source: ${listeners}`);
console.log('INTERACTIONS OK');
process.exit(0);
