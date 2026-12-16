// 1.1.0: card preferences live in Home Assistant (attribute card_settings + smart_heating.set_card_settings).
// They must survive a browser cache clean and be the same on every device.
import fs from 'node:fs';
import { JSDOM } from 'jsdom';

const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'https://localhost/', pretendToBeVisual: true });
const { window } = dom;
Object.assign(global, { window, document: window.document, HTMLElement: window.HTMLElement, customElements: window.customElements,
  CustomEvent: window.CustomEvent, Event: window.Event, localStorage: window.localStorage, setInterval: window.setInterval, clearInterval: window.clearInterval });
globalThis.SH_SEND_DELAY_MS = 0;
(0, eval)(fs.readFileSync(process.argv[2], 'utf8'));

const fail = (m) => { console.error('SETTINGS SYNC FAIL:', m); process.exit(1); };
const wait = (ms) => new Promise(r => setTimeout(r, ms));
const mkHass = (entity, settings, extra = {}) => {
  const calls = [];
  const attrs = { current_temperature: 21, temperature: 22, min_temp: 5, max_temp: 35, ...extra };
  if (settings !== undefined) attrs.card_settings = settings;
  return { calls, hass: { states: { [entity]: { state: 'heat', attributes: attrs } },
    callService: (...a) => { calls.push(a); return Promise.resolve(); }, language: 'uk', locale: { language: 'uk' }, themes: { darkMode: true } } };
};
const mount = async (entity, hass, config = {}) => {
  const el = document.createElement('smart-heating-card');
  el.setConfig({ type: 'custom:smart-heating-card', entity, ...config });
  el.hass = hass;
  document.body.appendChild(el);
  await wait(30);
  return el;
};
const saved = (calls) => calls.filter(c => c[0] === 'smart_heating' && c[1] === 'set_card_settings');
const isDark = (el) => el.shadowRoot.querySelector('ha-card')?.classList.contains('sh-theme-dark');

// 1. Old browser settings move to HA once, when HA has none yet.
localStorage.setItem('smart-heating-theme', 'light');
localStorage.setItem('smart-heating-language', 'en');
localStorage.setItem('smart_heating_labels', JSON.stringify({ title: 'Дім' }));
{
  const { hass, calls } = mkHass('climate.a', {});
  await mount('climate.a', hass);
  await wait(500);
  const s = saved(calls);
  if (s.length !== 1) fail(`migration should save once, got ${s.length}`);
  const st = s[0][2].settings;
  if (st.theme !== 'light' || st.language !== 'en' || st.labels?.title !== 'Дім') fail('migration payload ' + JSON.stringify(st));
}

// 2. Another device / cleared cache: HA settings win over (missing or different) browser values.
localStorage.clear();
localStorage.setItem('smart-heating-theme', 'dark');
localStorage.setItem('smart-heating-temp-step', '0.3');
{
  const { hass, calls } = mkHass('climate.b', { theme: 'light', language: 'en', labels: { title: 'Дача' }, labels_visible: {} }, { temp_step: 1 });
  const el = await mount('climate.b', hass);
  await wait(500);
  if (isDark(el)) fail('theme from HA (light) must override the stale browser value');
  if (el._language() !== 'en') fail('language from HA must be used');
  if (!el.shadowRoot.innerHTML.includes('Дача')) fail('label from HA must be shown');
  if (el._tempStep() !== 1) fail('temp step from HA must override the browser value');
  if (saved(calls).length) fail('must not overwrite existing HA settings with browser values');
  // A change is written to HA (merged patch), and is shown at once.
  el.shadowRoot.querySelector('[data-theme-toggle]').click();
  await wait(30);
  if (!isDark(el)) fail('theme toggle must apply at once');
  await wait(500);
  const s = saved(calls);
  if (s.length !== 1 || s[0][2].settings.theme !== 'dark' || s[0][2].entity_id !== 'climate.b') fail('theme toggle must save to HA ' + JSON.stringify(s));
}

// 3. Fully cleared browser storage: everything still comes from HA.
localStorage.clear();
{
  const { hass } = mkHass('climate.c', { theme: 'dark', language: 'en', theme_schedule: { enabled: false, light: '06:30', dark: '21:00' } });
  const el = await mount('climate.c', hass);
  if (!isDark(el) || el._language() !== 'en' || el._themeSched().light !== '06:30') fail('cleared cache must not reset settings');
}

// 4. Older integration without card_settings: browser storage only, no unknown service calls.
localStorage.clear();
localStorage.setItem('smart-heating-language', 'en');
{
  const { hass, calls } = mkHass('climate.d', undefined);
  const el = await mount('climate.d', hass);
  await wait(500);
  if (el._language() !== 'en') fail('fallback to the browser value');
  if (saved(calls).length) fail('must not call set_card_settings on an older integration');
}
console.log('SETTINGS SYNC OK');
process.exit(0);
