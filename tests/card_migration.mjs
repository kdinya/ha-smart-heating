// 1.1.0: the redesign came from ha-smart-heating-card-beta. Beta dashboards and beta browser settings keep working.
import fs from 'node:fs';
import { JSDOM } from 'jsdom';

const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'https://localhost/', pretendToBeVisual: true });
const { window } = dom;
Object.assign(global, { window, document: window.document, HTMLElement: window.HTMLElement, customElements: window.customElements,
  CustomEvent: window.CustomEvent, Event: window.Event, localStorage: window.localStorage, setInterval: window.setInterval, clearInterval: window.clearInterval });
window.localStorage.setItem('smart-heating-card-beta-language', 'en');
window.localStorage.setItem('smart-heating-card-beta-theme', 'light');
globalThis.SH_SEND_DELAY_MS = 0;
(0, eval)(fs.readFileSync(process.argv[2], 'utf8'));

const fail = (m) => { console.error('MIGRATION FAIL:', m); process.exit(1); };
const Card = customElements.get('smart-heating-card');
const Beta = customElements.get('smart-heating-card-beta');
if (!Card || !customElements.get('smart-heating-card-editor')) fail('smart-heating-card is not registered');
if (!Beta || !(Beta.prototype instanceof Card)) fail('custom:smart-heating-card-beta alias is missing');
if (!window.customCards.some(c => c.type === 'smart-heating-card')) fail('card picker entry missing');
if (window.customCards.some(c => c.type === 'smart-heating-card-beta')) fail('beta must not appear twice in the card picker');
if (Card.getStubConfig({ states: { 'climate.x': {} } }).type !== 'custom:smart-heating-card') fail('stub config type');

const hass = { states: { 'climate.x': { state: 'heat', attributes: { current_temperature: 21, temperature: 22, min_temp: 5, max_temp: 35 } } },
  callService: async () => {}, language: 'uk', themes: { darkMode: true }, locale: { language: 'uk' } };
const el = document.createElement('smart-heating-card-beta');
el.setConfig({ type: 'custom:smart-heating-card-beta', entity: 'climate.x' });
el.hass = hass;
document.body.appendChild(el);
await new Promise(r => setTimeout(r, 50));
if (!el.shadowRoot || !el.shadowRoot.innerHTML.length) fail('beta alias does not render');
if (window.localStorage.getItem('smart-heating-language') !== 'en') fail('beta language was not taken over');
if (window.localStorage.getItem('smart-heating-theme') !== 'light') fail('beta theme was not taken over');
console.log('MIGRATION OK');
process.exit(0);
