// Statistics window: table of the periods when Contact 1 (the switch chosen as switch_1 in the settings) was closed.
import fs from 'node:fs';
import { JSDOM } from 'jsdom';

const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'https://localhost/', pretendToBeVisual: true });
const { window } = dom;
for (const k of ['window', 'document', 'HTMLElement', 'customElements', 'CustomEvent', 'Event', 'localStorage', 'setInterval', 'clearInterval', 'getComputedStyle']) global[k] = k === 'window' ? window : k === 'getComputedStyle' ? window.getComputedStyle.bind(window) : window[k];
globalThis.requestAnimationFrame = undefined;
globalThis.SH_SEND_DELAY_MS = 0;
(0, eval)(fs.readFileSync(process.argv[2] || 'www/smart-heating-card.js', 'utf8'));

const fail = (m) => { throw new Error('c1 log: ' + m); };
const day = '2026-12-18';
const at = (h, m) => new Date(`${day}T${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:00`).getTime() / 1000;
const climate = (sw) => ({ state: 'heat', attributes: { current_temperature: 21.4, temperature: 22, min_temp: 5, max_temp: 35, switch_1: sw, contact_1_enabled: true } });
const hass = { states: { 'climate.z': climate('switch.relay_a'), 'switch.relay_a': { state: 'off', attributes: { friendly_name: 'Relay A' } }, 'switch.relay_b': { state: 'off', attributes: { friendly_name: 'Relay B' } } }, callService: () => {} };
const card = document.createElement('smart-heating-card');
document.body.appendChild(card);
card.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.z', language: 'uk' });
card.hass = hass;
card._statsDate = day;
card._fetchHistoryForStats = () => {};
card._statsHistory = {
  'climate.z': [],
  'switch.relay_a': [{ s: 'off', lu: at(0, 0) }, { s: 'on', lu: at(6, 0) }, { s: 'off', lu: at(7, 30) }, { s: 'on', lu: at(10, 0) }, { s: 'unavailable', lu: at(10, 20) }, { s: 'on', lu: at(21, 0) }],
  'switch.relay_b': [{ s: 'on', lu: at(0, 0) }, { s: 'off', lu: at(1, 5) }],
};
card._statsOpen = true;
card.render();
const root = card.shadowRoot;
const rows = () => [...root.querySelectorAll('.stats-c1-log tbody tr:not(.stats-c1-gap)')].map(r => [...r.children].map(c => c.textContent.trim()));
const head = () => root.querySelector('.stats-c1-log').firstElementChild.textContent;
let r = rows();
const want = [['1', '06:00', '07:30', '1 год 30 хв'], ['2', '10:00', '10:20 (немає зв’язку)', '20 хв'], ['3', '21:00', '23:59', '3 год 0 хв']];
if (JSON.stringify(r) !== JSON.stringify(want)) fail('rows ' + JSON.stringify(r));
if (!head().includes('Relay A')) fail('name ' + head());
const gaps = [...root.querySelectorAll('.stats-c1-log tbody tr.stats-c1-gap')].map(r => [...r.children].map(c => c.textContent.trim()).filter(Boolean));
if (JSON.stringify(gaps) !== JSON.stringify([['Котел не працював', '2 год 30 хв'], ['Котел не працював', '10 год 40 хв']])) fail('gaps ' + JSON.stringify(gaps));
if (!root.querySelector('.stats-c1-log tfoot').textContent.includes('4 год 50 хв')) fail('total');
if (root.querySelector('.stats-c1-log').innerHTML.includes('undefined')) fail('undefined text');
if (root.querySelector('.stats-backdrop').textContent.includes('undefined')) fail('undefined in the statistics window');
if (root.querySelector('.stats-day-prev').textContent.trim() !== '◀ Вчора') fail('prev day ' + root.querySelector('.stats-day-prev').textContent);
for (const t of ['Добова статистика роботи', 'Температура за добу', 'У кімнаті', 'Час роботи контакту #1', 'Циклів запуску', 'історії Home Assistant']) if (!root.querySelector('.stats-backdrop').textContent.includes(t)) fail('missing text ' + t);

// another contact chosen in the settings -> its history is used
card.hass = { ...hass, states: { ...hass.states, 'climate.z': climate('switch.relay_b') } };
card.render();
r = rows();
if (JSON.stringify(r) !== JSON.stringify([['1', '00:00', '01:05', '1 год 5 хв']])) fail('switch_1 change ' + JSON.stringify(r));
if (!head().includes('Relay B')) fail('name b');

// English
card.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.z', language: 'en' });
card.render();
if (!head().includes('When the boiler was allowed to run')) fail('en title ' + head());
if (root.querySelector('.stats-backdrop').textContent.includes('undefined')) fail('undefined in the English statistics window');

// no contact selected
card.hass = { ...hass, states: { ...hass.states, 'climate.z': climate('') } };
card.render();
if (!root.querySelector('.stats-c1-log').textContent.includes('Contact 1 is not selected')) fail('no entity');
console.log('C1 LOG OK');
process.exit(0);
