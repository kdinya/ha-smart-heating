// 1.1.1: every slider of the visual editor is checked: the value is stored in the card config, the editor
// reopens with it, the card output changes, reset brings back the default and −/+ step it.
// lb_gap / rb_gap shape the blocks from measured layout (checked in a real browser), send_delay is timing only.
import fs from 'node:fs';
import { JSDOM } from 'jsdom';
const dom = new JSDOM('<!doctype html><html><body></body></html>', { url: 'https://localhost/', pretendToBeVisual: true });
const { window } = dom;
for (const k of ['window','document','HTMLElement','customElements','CustomEvent','Event','localStorage','setInterval','clearInterval','MutationObserver','requestAnimationFrame','cancelAnimationFrame','FormData']) global[k] = k==='window'?window:window[k];
globalThis.SH_SEND_DELAY_MS = 0;
const src = fs.readFileSync(process.argv[2],'utf8');
(0,eval)(src);
const TAG = src.includes("customElements.define('smart-heating-card-beta-editor'")?'smart-heating-card-beta':'smart-heating-card';
const ETAG = TAG+'-editor';
const ENTITY='climate.smart_heating';
const attrs={current_temperature:20.3,temperature:22.6,humidity:41,heating:true,hvac_action:'heating',min_temp:15,max_temp:25,target_temp_step:.1,eco_temperature:19,
 hysteresis_on:.2,hysteresis_off:.4,relay_timeout:60,min_target_temperature:15,max_target_temperature:25,temp_step:.1,switch_1:'switch.b',switch_2:'switch.p',
 contact_1_enabled:true,contact_2_enabled:false,contact_1_state:true,outdoor_temperature:'-2.2',wind:'2.3',weather_condition:'snowy',
 outage_entity:'sensor.o',outage_control_enabled:true,outage_pre_off_min:1,outage_resume_min:15,preheat_enabled:true,preheat_lead_min:20,preheat_delta:.1,preheat_mode:'off_delta',power_mode:'grid'};
const calls=[];
const hass=()=>({states:{[ENTITY]:{state:'heat',attributes:{...attrs}},'switch.b':{state:'on',attributes:{}},'switch.p':{state:'off',attributes:{}}},locale:{language:'uk'},language:'uk',
 callService:(...a)=>{calls.push(a);return Promise.resolve()},callWS:()=>Promise.resolve({}),callApi:()=>Promise.resolve([]),fetchWithAuth:()=>Promise.resolve({ok:false})});
const flush=(ms=30)=>new Promise(r=>setTimeout(r,ms));
const renderCard=async cfg=>{const c=document.createElement(TAG);document.body.appendChild(c);c.setConfig({type:'custom:'+TAG,entity:ENTITY,...cfg});c.hass=hass();await flush(20);
  const html=c.shadowRoot.innerHTML.replace(/\d{1,2}:\d{2}(:\d{2})?/g,'T').replace(/data-ts="[^"]*"/g,'');c.remove();return html;};
const ed=document.createElement(ETAG);document.body.appendChild(ed);
let lastCfg=null;ed.addEventListener('config-changed',e=>{lastCfg=e.detail.config});
ed.setConfig({type:'custom:'+TAG,entity:ENTITY});ed.hass=hass();
ed._open={general:1,background:1,layout:1,left:1,center:1,right:1,panel:1,appearance:1};ed.render();await flush();
const sliders=[...ed.shadowRoot.querySelectorAll('input[type=range]')].map(el=>({key:el.id,min:+el.min,max:+el.max,step:+el.step,value:+el.value,def:+el.dataset.default,invert:el.dataset.invert==='1',scale:+el.dataset.scale,span:+el.dataset.span}));
console.log('editor sliders:',sliders.length);
const problems=[];
const base={wide:await renderCard({layout:'wide'}),mobile:await renderCard({layout:'mobile'})};
const only=process.argv[3]?new RegExp(process.argv[3]):null;
const NO_VISUAL=new Set(['send_delay','lb_gap','rb_gap']);
for(const s of sliders){
  if(only&&!only.test(s.key))continue;
  if(Math.abs(s.value-s.def)>1e-9) problems.push(`${s.key}: shown ${s.value} but default ${s.def}`);
  const el=()=>ed.shadowRoot.getElementById(s.key);
  for(const target of [s.min,s.max]){
    const e=el(); e.value=String(target); e.dispatchEvent(new window.Event('change',{bubbles:true})); await flush(5);
    const stored=lastCfg?.[s.key];
    const expect=s.invert?Number((s.span*(1-target/s.scale)).toFixed(6)):Number((target/s.scale).toFixed(6));
    if(stored!==expect) problems.push(`${s.key}: set ${target}, stored ${stored}, expected ${expect}`);
    const ed2=document.createElement(ETAG);document.body.appendChild(ed2);ed2.setConfig({...lastCfg});ed2.hass=hass();ed2._open=ed._open;ed2.render();
    const shown=+ed2.shadowRoot.getElementById(s.key).value; ed2.remove();
    if(Math.abs(shown-target)>1e-6) problems.push(`${s.key}: saved ${target}, editor reopens at ${shown}`);
    const isDefault=Math.abs(target-s.def)<1e-9;
    let changed=NO_VISUAL.has(s.key)||isDefault;if(!changed)for(const layout of ['wide','mobile']){const h=await renderCard({layout,[s.key]:stored});if(h!==base[layout]){changed=true;break;}}
    if(!changed) problems.push(`${s.key}: value ${target} (stored ${stored}) changes nothing in the card`);
  }
  ed.shadowRoot.querySelector(`[data-reset="${s.key}"]`).click(); await flush(5);
  const exp=s.invert?Number((s.span*(1-s.def/s.scale)).toFixed(6)):Number((s.def/s.scale).toFixed(6));
  if(Math.abs((lastCfg?.[s.key])-exp)>1e-6) problems.push(`${s.key}: reset stored ${lastCfg?.[s.key]}, expected ${exp}`);
  const plus=ed.shadowRoot.querySelector(`[data-step="${s.key}"][data-delta="${s.step}"]`);const minus=ed.shadowRoot.querySelector(`[data-step="${s.key}"][data-delta="-${s.step}"]`);
  if(!plus||!minus) problems.push(`${s.key}: −/+ missing`); else { const v0=+el().value; plus.click(); await flush(5); const v1=+el().value; if(v0<s.max && !(v1>v0)) problems.push(`${s.key}: + does nothing (${v0}→${v1})`); minus.click(); await flush(5); if(Math.abs(+el().value-v0)>1e-6) problems.push(`${s.key}: −/+ not symmetric (${v0}→${v1}→${el().value})`);}
}
if(sliders.length<100)problems.push(`only ${sliders.length} editor sliders found`);
console.log(problems.length?problems.join('\n'):`editor sliders: ${sliders.length} ok`);
process.exit(problems.length?1:0);
