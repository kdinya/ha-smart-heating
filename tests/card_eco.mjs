import fs from 'node:fs';
import { JSDOM } from 'jsdom';

// Eco is easy to see: green spinning scale, green −/+ rings, a green Eco mark at the room temperature,
// a green Eco badge on the schedule button and an Eco on/off button next to the theme button.
const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'https://localhost/', pretendToBeVisual: true });
const { window } = dom;
for (const k of ['HTMLElement', 'customElements', 'CustomEvent', 'Event', 'localStorage', 'setInterval', 'clearInterval']) global[k] = window[k];
global.window = window; global.document = window.document; globalThis.SH_SEND_DELAY_MS = 0;
(0, eval)(fs.readFileSync(process.argv[2], 'utf8'));
const fail = m => { console.error('ECO FAIL:', m); process.exit(1); };
const future = Math.floor(Date.now() / 1000) + 3600;
const mk = (extra, calls) => ({ states: { 'climate.x': { state: 'heat', attributes: Object.assign({
  current_temperature: 21.4, temperature: 22, min_temp: 5, max_temp: 35, eco_temperature: 18 }, extra) } },
  callService: (d, s, x) => calls.push([d, s, x]) });
for (const layout of ['wide', 'mobile']) {
  for (const lang of ['uk', 'en']) {
    const calls = [];
    const card = document.createElement('smart-heating-card');
    document.body.appendChild(card);
    card.setConfig({ type: 'custom:smart-heating-card', entity: 'climate.x', language: lang, layout, dial_effects: true });
    card.hass = mk({}, calls);
    let R = card.shadowRoot;
    if (R.querySelector('.temp-eco')) fail(`${layout}: no Eco mark without Eco`);
    if (R.querySelector('.adjust').classList.contains('is-eco')) fail(`${layout}: −/+ must be orange without Eco`);
    if (R.querySelector('.dial-fx').classList.contains('fx-eco')) fail(`${layout}: scale must not be green without Eco`);
    const t = R.querySelector('[data-eco-toggle]');
    if (R.querySelector('.sh-status').style.getPropertyValue('--n') !== '2') fail(`${layout}: status row icon count`);
    if (!t || t.closest('.sh-status') === null) fail(`${layout}: Eco button must be in the theme row`);
    if (t.getAttribute('aria-pressed') !== 'false' || !t.title) fail(`${layout}: Eco button label/state`);
    t.click();
    const c = calls.find(x => x[1] === 'set_eco_timer');
    if (!c || c[2].duration !== 1440 || c[2].entity_id !== 'climate.x') fail(`${layout}: Eco on must call set_eco_timer 1440, got ${JSON.stringify(calls)}`);
    window.localStorage.clear(); // the click also stores a local timer; here HA is the source
    // target equal to the Eco temperature: green −/+ only
    card.hass = mk({ temperature: 18, eco_timer_until: 0 }, calls); card.render(); R = card.shadowRoot;
    if (!R.querySelector('.adjust').classList.contains('is-eco')) fail(`${layout}: −/+ green when target = Eco`);
    // target = Eco temperature looks exactly like Eco (the Eco button still shows the real timer)
    if (!R.querySelector('.temp .temp-eco')) fail(`${layout}: target = Eco shows the Eco mark`);
    if (!R.querySelector('.dial-fx').classList.contains('fx-eco')) fail(`${layout}: target = Eco makes the scale green`);
    { const pb = R.querySelector('[data-program-btn]'), bd = pb.querySelector('.badge');
      if (!pb.classList.contains('is-eco') || !bd || bd.textContent !== 'ECO' || !/#22c55e/.test(bd.getAttribute('style'))) fail(`${layout}: target = Eco gives the green ECO badge`); }
    if (R.querySelector('[data-eco-toggle]').classList.contains('is-on')) fail(`${layout}: Eco button follows the real timer`);
    // Eco on
    calls.length = 0;
    card.hass = mk({ eco_timer_until: future }, calls); card.render(); R = card.shadowRoot;
    const mark = R.querySelector('.temp .temp-eco');
    if (!mark) fail(`${layout}: Eco mark at the room temperature`);
    if (!/18\.0/.test(mark.querySelector('.temp-eco-val').textContent)) fail(`${layout}: Eco temperature in the mark`);
    if (mark.querySelector('.temp-eco-word').textContent.trim() !== (lang === 'uk' ? 'ЕКО' : 'ECO')) fail(`${layout}: Eco word translated`);
    if (R.querySelector('.program-pill')) fail(`${layout}: Eco is no longer shown above the dial`);
    if (!R.querySelector('.adjust').classList.contains('is-eco')) fail(`${layout}: −/+ green in Eco`);
    if (!R.querySelector('.dial-fx').classList.contains('fx-eco')) fail(`${layout}: scale green in Eco`);
    const prog = R.querySelector('[data-program-btn]');
    if (!prog.classList.contains('is-eco') || !/#22c55e/.test(prog.querySelector('.badge').getAttribute('style'))) fail(`${layout}: green Eco badge on the panel`);
    const t2 = R.querySelector('[data-eco-toggle]');
    if (t2.getAttribute('aria-pressed') !== 'true' || !t2.classList.contains('is-on')) fail(`${layout}: Eco button shows on`);
    t2.click();
    if (!calls.some(x => x[1] === 'set_eco_timer' && x[2].duration === 0)) fail(`${layout}: Eco off must cancel the timer`);
    window.localStorage.clear();
    // −/+ away from Eco while Eco is on keeps green; the instant display path updates the class
    card.hass = mk({ temperature: 18.5, eco_timer_until: 0 }, calls); card.render(); R = card.shadowRoot;
    if (R.querySelector('.adjust').classList.contains('is-eco')) fail(`${layout}: 18.5 is not Eco`);
    R.querySelector('.adjust button[data-delta^="-"]').click();
    if (!R.querySelector('.adjust').classList.contains('is-eco')) fail(`${layout}: −/+ turn green at once when the target reaches Eco`);
    if (!R.querySelector('.temp .temp-eco') || !R.querySelector('.dial-fx').classList.contains('fx-eco')) fail(`${layout}: the whole Eco look appears at once when the target reaches Eco`);
    if (R.querySelector('.target-int').textContent + R.querySelector('.target-dec').textContent !== '18.0') fail(`${layout}: the new target stays on screen`);
    R.querySelector('.adjust button[data-delta^="-"]').click();
    if (R.querySelector('.temp .temp-eco') || R.querySelector('.adjust').classList.contains('is-eco')) fail(`${layout}: leaving the Eco temperature drops the Eco look at once`);
    card.remove();
  }
}
console.log('ECO OK');
process.exit(0);
