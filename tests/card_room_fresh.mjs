import fs from 'node:fs';
import { JSDOM } from 'jsdom';

// A room temperature the sensor has not confirmed since the HA start is dimmed with a hint; a fresh one is not.
const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'https://localhost/', pretendToBeVisual: true });
const { window } = dom;
for (const k of ['HTMLElement', 'customElements', 'CustomEvent', 'Event', 'localStorage', 'setInterval', 'clearInterval']) global[k] = window[k];
global.window = window; global.document = window.document;
(0, eval)(fs.readFileSync(process.argv[2], 'utf8'));
const hass = fresh => ({ states: { 'climate.smart_heating': { state: 'heat', attributes: {
  current_temperature: 22.5, temperature: 22, heating: true, hvac_action: 'heating', min_temp: 5, max_temp: 35, room_temperature_fresh: fresh } } }, callService: () => {} });
for (const layout of ['wide', 'mobile']) {
  const card = document.createElement('smart-heating-card');
  document.body.appendChild(card);
  card.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.smart_heating', language: 'uk', layout });
  card.hass = hass(false);
  let t = card.shadowRoot.querySelector('.temp');
  if (!t.classList.contains('temp-stale') || !t.title) throw new Error(`${layout}: an old room value must be dimmed with a hint`);
  card.hass = hass(true); card.render();
  t = card.shadowRoot.querySelector('.temp');
  if (t.classList.contains('temp-stale') || t.title) throw new Error(`${layout}: a fresh room value must not be dimmed`);
  card.hass = hass(undefined); card.render();
  if (card.shadowRoot.querySelector('.temp').classList.contains('temp-stale')) throw new Error(`${layout}: older integrations have no flag`);
}
console.log('card room fresh ok');
process.exit(0);
