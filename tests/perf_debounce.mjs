// 0.10.0: the card shows a −/+ change at once but sends it to Home Assistant only after the taps stop
// (default 800 ms, `send_delay` in the config), so a burst of taps is one service call. Also checks that a
// pending value is sent when the card is removed, that only the changed part of the card is re-parsed,
// and that each cached card part is exactly one element.
import fs from 'node:fs';
import { JSDOM } from 'jsdom';

const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'https://localhost/', pretendToBeVisual: true });
const { window } = dom;
for (const k of ['window', 'document', 'HTMLElement', 'customElements', 'CustomEvent', 'Event', 'localStorage', 'setInterval', 'clearInterval', 'MutationObserver', 'requestAnimationFrame', 'cancelAnimationFrame']) {
  global[k] = k === 'window' ? window : window[k];
}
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

const sets = () => calls.filter(([d, s]) => d === 'climate' && s === 'set_temperature');
const plus = '.adjust button:not([data-delta^="-"])';
const shown = () => ($('.target-int')?.textContent + '.' + $('.target-dec')?.textContent).replace('..', '.');
const sleep = ms => new Promise(r => setTimeout(r, ms));
let n = 0; const ok = () => n++;

calls.length = 0;
for (let i = 0; i < 5; i++) await click(plus);
if (shown() !== '24.5') throw new Error('target not shown at once: ' + shown()); ok();
if (sets().length) throw new Error('sent before the taps stopped: ' + JSON.stringify(sets())); ok();
await sleep(900);
if (sets().length !== 1 || sets()[0][2].temperature !== 24.5) throw new Error('burst not sent as one call: ' + JSON.stringify(sets())); ok();

// a confirmed value from HA does not roll the screen back, and the next tap continues from it
await update({ temperature: 24.5 }); calls.length = 0;
await click(plus); if (shown() !== '25.0') throw new Error('next tap after confirm: ' + shown()); ok();

// pending value is not lost when the card is removed (dashboard view changed)
card.remove();
if (sets().length !== 1 || sets()[0][2].temperature !== 25) throw new Error('pending value not sent on remove: ' + JSON.stringify(sets())); ok();
document.body.appendChild(card); await flush();

// send_delay: 0 sends at once
card.setConfig({ type: 'custom:smart-heating-card', entity: ENTITY, language: 'en', send_delay: 0 });
await update({ temperature: 22 }); calls.length = 0;
await click(plus); if (sets().length !== 1) throw new Error('send_delay 0 must send at once'); ok();

// cached parts are single elements, so skipping an unchanged part is safe
for (const [k, h] of Object.entries(card._partsNext || {})) {
  const t = document.createElement('template'); t.innerHTML = h;
  if (t.content.childNodes.length !== 1) throw new Error('card part ' + k + ' is not one element');
}
if (Object.keys(card._partsNext || {}).length < 5) throw new Error('card parts missing'); ok();

// a room temperature update only touches the dial text
await sleep(50);
const mo = new MutationObserver(() => {}); mo.observe(card.shadowRoot, { subtree: true, childList: true, attributes: true, characterData: true });
await update({ current_temperature: 21.9 });
const muts = mo.takeRecords(); mo.disconnect();
if (muts.length > 3) throw new Error('room temperature update changed ' + muts.length + ' DOM nodes'); ok();

// 1.1.1: a −/+ tap marks only the part with the target digits as changed, so the next update does not re-check the whole card
{
  await update({ temperature: 22 });
  const before = Object.keys(card._partsDom || {}).length;
  await click(plus);
  const after = Object.keys(card._partsDom || {});
  if (before < 5 || after.length !== before - 1) throw new Error('tap must mark one card part as changed, kept ' + after.length + ' of ' + before);
  const P = Object.getPrototypeOf(card); const orig = P._morph; let morphs = 0;
  P._morph = function (...x) { morphs++; return orig.apply(this, x); };
  await update({ temperature: 22.5 });
  P._morph = orig;
  if (morphs > 200) throw new Error('update after a tap re-checked ' + morphs + ' nodes (whole card)'); ok();
}

// 1.1.1: a card that is not on the page does no work for state updates and redraws once when it comes back
{
  card.remove(); await flush();
  const P = Object.getPrototypeOf(card); const orig = P._setRootHtml; let renders = 0;
  P._setRootHtml = function (...x) { renders++; return orig.apply(this, x); };
  for (let i = 0; i < 5; i++) await update({ current_temperature: 20 + i / 10 });
  if (renders) { P._setRootHtml = orig; throw new Error('detached card rendered ' + renders + ' times'); }
  document.body.appendChild(card); await flush();
  P._setRootHtml = orig;
  if (renders !== 1) throw new Error('card must redraw once after it is back, got ' + renders);
  if (!$('.room-int, .temp') ) throw new Error('card content missing after reattach'); ok();
}
console.log(`debounce: ${n} checks OK`);
console.log('DEBOUNCE OK');
process.exit(0);
