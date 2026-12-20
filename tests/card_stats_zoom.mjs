// Statistics chart zoom: +/−/reset buttons, wheel, drag and two-finger pinch change only the chart,
// the statistics window is not rebuilt, the time grid gets finer, a new day starts unzoomed.
import fs from 'node:fs';
import { JSDOM } from 'jsdom';

const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'https://localhost/', pretendToBeVisual: true });
const { window } = dom;
for (const k of ['window', 'document', 'HTMLElement', 'customElements', 'CustomEvent', 'Event', 'localStorage', 'setInterval', 'clearInterval', 'getComputedStyle']) global[k] = k === 'window' ? window : k === 'getComputedStyle' ? window.getComputedStyle.bind(window) : window[k];
globalThis.requestAnimationFrame = undefined; // apply zoom at once
globalThis.SH_SEND_DELAY_MS = 0;
(0, eval)(fs.readFileSync(process.argv[2] || 'www/smart-heating-card.js', 'utf8'));

const fail = (m) => { throw new Error('stats zoom: ' + m); };
const hass = { states: { 'climate.z': { state: 'heat', attributes: {
  current_temperature: 21.4, temperature: 22, min_temp: 5, max_temp: 35, switch_1: 'switch.a', switch_2: 'switch.b', contact_1_enabled: true,
} } }, callService: () => {} };
const card = document.createElement('smart-heating-card');
document.body.appendChild(card);
card.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.z', language: 'uk' });
card.hass = hass;
const day = '2026-12-18';
const pt = (h, m, cur) => ({ a: { current_temperature: cur, temperature: 22, effective_target_temperature: 22 }, lu: new Date(`${day}T${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:00`).getTime() / 1000 });
const hist = [];
for (let i = 0; i < 24 * 6; i++) hist.push(pt(Math.floor(i / 6), (i % 6) * 10, 21.9 + 0.3 * Math.sin(i / 3)));
card._statsDate = day;
card._fetchHistoryForStats = () => {};
card._statsHistory = { 'climate.z': hist };
card._statsOpen = true;
card.render();

const root = card.shadowRoot;
const box = root.querySelector('.stats-zoom-box');
if (!box) fail('zoom box missing');
const range = () => root.querySelector('.stats-zoom-range').textContent;
const labels = () => [...root.querySelectorAll('.stats-chart-svg text')].map(t => t.textContent).filter(t => /\d\d:\d\d/.test(t));
const modal = root.querySelector('.stats-backdrop');
if (range() !== '00:00–24:00') fail('initial range ' + range());
if (labels().join(',') !== '00:00,06:00,12:00,18:00,24:00') fail('initial grid ' + labels());
if (!root.querySelector('[data-stats-zoom="out"]').disabled || !root.querySelector('[data-stats-zoom="reset"]').disabled) fail('out/reset should be disabled unzoomed');
for (const k of ['in', 'out', 'reset']) { const b = root.querySelector(`[data-stats-zoom="${k}"]`); if (!b.getAttribute('aria-label') || b.getAttribute('aria-label').includes('undefined')) fail('label ' + k); }

const click = (k) => root.querySelector(`[data-stats-zoom="${k}"]`).dispatchEvent(new window.MouseEvent('click', { bubbles: true, composed: true }));
click('in'); click('in'); click('in'); // 24 h -> 3 h around noon
if (range() !== '10:30–13:30') fail('range after 3× zoom in ' + range());
const l3 = labels();
if (l3.length < 3 || !l3.every(t => /^1[0-3]:(00|30)$/.test(t))) fail('fine grid ' + l3);
if (root.querySelector('.stats-backdrop') !== modal) fail('window was rebuilt by zoom');
card.hass = { ...hass, states: { ...hass.states } };
card.render();
if (root.querySelector('.stats-backdrop') !== modal) fail('window rebuilt by render after zoom');
if (range() !== '10:30–13:30') fail('render lost the zoom');

// drag right by a quarter of the plot -> earlier
const svgEl = root.querySelector('.stats-chart-svg');
svgEl.getBoundingClientRect = () => ({ left: 0, top: 0, width: 520, height: 190, right: 520, bottom: 190 });
const pe = (type, id, x) => { const e = new window.MouseEvent(type, { bubbles: true, composed: true, clientX: x, button: 0 }); Object.defineProperty(e, 'pointerId', { value: id }); Object.defineProperty(e, 'pointerType', { value: 'touch' }); return e; };
root.querySelector('.stats-chart-svg').dispatchEvent(pe('pointerdown', 1, 300));
if (!card._statsGesture) fail('drag did not start');
card.render(); // a hass update during the gesture waits
if (!card._statsRenderPending) fail('render during gesture should wait');
box.dispatchEvent(pe('pointermove', 1, 300 + 470 / 4));
box.dispatchEvent(pe('pointerup', 1, 300 + 470 / 4));
if (card._statsGesture) fail('gesture not finished');
if (range() !== '09:45–12:45') fail('drag range ' + range());
if (root.querySelector('.stats-backdrop') !== modal) fail('window rebuilt after drag');

// pinch: fingers apart ×2 -> half span
const s1 = root.querySelector('.stats-chart-svg');
s1.getBoundingClientRect = svgEl.getBoundingClientRect;
s1.dispatchEvent(pe('pointerdown', 2, 225));
s1.dispatchEvent(pe('pointerdown', 3, 325));
box.dispatchEvent(pe('pointermove', 3, 425));
box.dispatchEvent(pe('pointerup', 2, 225)); box.dispatchEvent(pe('pointerup', 3, 425));
const z = card._statsZoomRange();
if (Math.abs((z.e - z.s) * 1440 - 90) > 0.5) fail('pinch span ' + (z.e - z.s) * 1440);

// wheel out to the whole day
const wheel = (dy) => { const w = root.querySelector('.stats-chart-svg'); w.getBoundingClientRect = svgEl.getBoundingClientRect; w.dispatchEvent(new window.WheelEvent('wheel', { bubbles: true, composed: true, cancelable: true, deltaY: dy, clientX: 260 })); };
for (let i = 0; i < 20; i++) wheel(100);
if (range() !== '00:00–24:00') fail('wheel out ' + range());
wheel(-100);
if (range() === '00:00–24:00') fail('wheel in did nothing');

// minimum 15 min
for (let i = 0; i < 12; i++) click('in');
if (Math.abs((card._statsZoomRange().e - card._statsZoomRange().s) * 1440 - 15) > 0.01) fail('min span');
if (!root.querySelector('[data-stats-zoom="in"]').disabled) fail('+ should be disabled at 15 min');
click('reset');
if (range() !== '00:00–24:00') fail('reset ' + range());

// a new day starts unzoomed
click('in');
root.querySelector('.stats-day-prev').dispatchEvent(new window.MouseEvent('click', { bubbles: true, composed: true }));
if (card._statsZoom) fail('zoom kept after day change');
console.log('STATS ZOOM OK');
process.exit(0);
