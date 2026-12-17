import fs from 'node:fs';
import { JSDOM } from 'jsdom';

// The dial must stay drawn when a new element appears in front of it (program/ECO pill), in both layouts.
const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'https://localhost/', pretendToBeVisual: true });
const { window } = dom;
for (const k of ['HTMLElement', 'customElements', 'CustomEvent', 'Event', 'localStorage', 'setInterval', 'clearInterval']) global[k] = window[k];
global.window = window; global.document = window.document;
(0, eval)(fs.readFileSync(process.argv[2], 'utf8'));

const hass = eco => ({ states: { 'climate.smart_heating': { state: 'heat', attributes: {
  current_temperature: 21.4, temperature: 22, heating: true, hvac_action: 'heating', min_temp: 5, max_temp: 35, eco_timer_until: eco } } }, callService: () => {} });
for (const layout of ['wide', 'mobile']) {
  const card = document.createElement('smart-heating-card');
  document.body.appendChild(card);
  card.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'uk', layout });
  card.hass = hass(0);
  const check = when => {
    const r = card.shadowRoot;
    if (!r.querySelector('[data-shp="dial"] .temp-int')) throw new Error(`${layout}: dial is empty ${when}`);
    if (r.querySelector('[data-sh-keep]')) throw new Error(`${layout}: a part stub was left in the card ${when}`);
  };
  check('after the first draw');
  card.hass = hass(Math.floor(Date.now() / 1000) + 3600); card.render();
  check('after the ECO pill appeared');
  card.hass = hass(0); card.render();
  check('after the ECO pill disappeared');
}
const css = fs.readFileSync(process.argv[2], 'utf8');
if (!css.includes("display:flex!important;align-items:baseline!important;")) throw new Error('room temperature digits must share one baseline');
console.log('card dial parts ok');
process.exit(0);
