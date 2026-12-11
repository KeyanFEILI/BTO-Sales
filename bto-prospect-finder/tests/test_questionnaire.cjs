/* Test the actual prebuilt form: numeric bounds, state, host submit and fallback. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const html = fs.readFileSync(path.join(__dirname,'../assets/questionnaire-inline.html'),'utf8');
const code = html.match(/<script>([\s\S]*?)<\/script>/)[1];

function mount(host={}) {
  const nodes=new Map(),radios=[],selects=new Map(),events={};let copied='';
  class Element {
    constructor(id=''){this.id=id;this.hidden=true;this.disabled=false;this.value='';this.textContent='';this.events={};this.options=[];}
    addEventListener(type,fn){this.events[type]=fn;}
    setCustomValidity(text){this.validityMessage=text;}
    focus(){this.focused=true;}
    select(){this.selected=true;}
    click(){this.clicked=true;}
  }
  for(const match of html.matchAll(/id="([^"]+)"/g))nodes.set(match[1],new Element(match[1]));
  for(const match of html.matchAll(/<input type="(radio|checkbox)" name="([^"]+)" value="([^"]*)"([^>]*)>/g))radios.push({type:match[1],name:match[2],value:match[3].replaceAll('&amp;','&'),checked:match[4].includes(' checked')});
  for(const match of html.matchAll(/<select id="([^"]+)" name="([^"]+)">([\s\S]*?)<\/select>/g)){
    const node=nodes.get(match[1]);node.name=match[2];
    node.options=[...match[3].matchAll(/<option value="([^"]*)"([^>]*)>/g)].map(o=>({value:o[1].replaceAll('&amp;','&'),selected:o[2].includes(' selected'),disabled:false}));
    node.value=node.options.find(o=>o.selected)?.value??node.options[0].value;selects.set(node.name,node);
  }
  const query=selector=>{
    if(selector.startsWith('#'))return nodes.get(selector.slice(1));
    const r=selector.match(/input\[name="([^"]+)"\]:checked/);if(r)return radios.find(x=>x.name===r[1]&&x.checked)||null;
    const s=selector.match(/select\[name="([^"]+)"\]/);return s?selects.get(s[1]):null;
  };
  const all=selector=>{const r=selector.match(/input\[name="([^"]+)"\]/);return r?radios.filter(x=>x.name===r[1]&&(!selector.endsWith(':checked')||x.checked)):[];};
  nodes.get('bto-finder-form').querySelector=query;nodes.get('bpf-brief').querySelector=query;nodes.get('bpf-brief').querySelectorAll=all;
  const window={openai:host,addEventListener:(type,fn)=>{events[type]=fn;}};
  const context=vm.createContext({document:{getElementById:id=>nodes.get(id),createElement:()=>new Element()},window,navigator:{clipboard:{writeText:async text=>{copied=text;}}},URL,Blob,setTimeout:fn=>fn(),console});
  vm.runInContext(code,context);
  const node=id=>nodes.get(id);
  return {node,radios,events,change:target=>node('bpf-brief').events.change({target}),submit:()=>node('bpf-brief').events.submit({preventDefault(){}}),copied:()=>copied};
}

(async()=>{
  assert.ok(html.length<16000);
  assert.equal((html.match(/<select /g)||[]).length,2);
  assert.ok(!html.includes('companies.json')&&!html.includes('fetch('));
  const calls=[],writes=[];
  const app=mount({sendFollowUpMessage:async value=>calls.push(value),setWidgetState:async value=>writes.push(value)});
  assert.equal(writes.length,0,'Rendering must not save or submit the brief.');
  assert.equal(calls.length,0);
  assert.equal(app.node('bpf-min').value,'100000000');
  assert.equal(app.node('bpf-max').value,'');
  app.node('bpf-min').value='1000000000';app.node('bpf-max').value='250000000';app.change();
  assert.equal(app.node('bpf-submit').disabled,true);
  assert.equal(app.node('bpf-error').hidden,false);
  assert.equal(app.node('bpf-max').value,'250000000','Invalid bounds must not silently change.');
  await app.submit();assert.equal(calls.length,0);
  app.node('bpf-max').value='1000000000';app.change();assert.equal(app.node('bpf-submit').disabled,false);
  await app.submit();assert.equal(calls.length,1);
  await app.submit();assert.equal(calls.length,1,'Duplicate submit must not start another search.');
  const brief=JSON.parse(calls[0].prompt.slice(calls[0].prompt.indexOf('\n')+1)).bto_prospect_finder;
  assert.equal(brief.min_revenue_eur,1000000000);assert.equal(brief.max_revenue_eur,1000000000);assert.equal(brief.company_count,15);
  assert.deepEqual(brief.locations,['Germany']);assert.deepEqual(brief.industries,['All industries']);
  assert.ok(!('revenue_range' in brief));
  app.events['openai:set_globals']({detail:{globals:{widgetState:{modelContent:{brief:{min_revenue_eur:100000000}}}}}});
  assert.equal(app.node('bpf-min').value,'1000000000','Late state must not overwrite edits.');
  const restored=mount({widgetState:{modelContent:{brief:{country:'Barcelona',min_revenue_eur:250000000,max_revenue_eur:4000000000}}}});
  assert.equal(restored.radios.find(r=>r.name==='locations'&&r.checked).value,'Barcelona');
  assert.equal(restored.node('bpf-min').value,'250000000');assert.equal(restored.node('bpf-max').value,'4000000000');
  const standalone=mount();await standalone.submit();assert.equal(standalone.node('bpf-actions').hidden,false);await standalone.node('bpf-copy').events.click();assert.equal(standalone.copied(),standalone.node('bpf-payload').value);
  const multi=mount(),input=(name,value)=>multi.radios.find(r=>r.name===name&&r.value===value);
  const austria=input('locations','Austria');austria.checked=true;multi.change(austria);
  const automotive=input('industries','Automotive');automotive.checked=true;multi.change(automotive);
  const energy=input('industries','Energy & Utilities');energy.checked=true;multi.change(energy);
  assert.equal(input('industries','All industries').checked,false);
  assert.equal(automotive.checked,true);assert.equal(energy.checked,true);
  await multi.submit();let data=JSON.parse(multi.node('bpf-payload').value).bto_prospect_finder;
  assert.deepEqual(data.locations,['Germany','Austria']);assert.deepEqual(data.industries,['Automotive','Energy & Utilities']);
  assert.equal(multi.node('bpf-industry-summary').textContent,'Automotive, Energy & Utilities');
  const allIndustries=input('industries','All industries');allIndustries.checked=true;multi.change(allIndustries);
  assert.equal(automotive.checked,false);assert.equal(energy.checked,false);
  for(const item of multi.radios.filter(r=>r.name==='locations'))item.checked=false;
  multi.change();assert.equal(multi.node('bpf-submit').disabled,true);assert.match(multi.node('bpf-error').textContent,/location/);
  input('locations','Germany').checked=true;allIndustries.checked=false;multi.change();
  assert.equal(multi.node('bpf-submit').disabled,true);assert.match(multi.node('bpf-error').textContent,/industry/);
  const saved=mount({widgetState:{modelContent:{brief:{locations:['Germany','Barcelona'],industries:['Automotive','Technology & Telecom'],service:'AI Act'}}}});
  assert.equal(saved.radios.filter(r=>r.name==='locations'&&r.checked).length,2);
  assert.equal(saved.radios.filter(r=>r.name==='industries'&&r.checked).length,2);
  assert.equal(saved.radios.find(r=>r.name==='service'&&r.checked).value,'AI Act');
  console.log('PASS: multi-location/industry unions; All industries exclusion; empty selections; legacy/new state restore; bounds; direct submission and copy fallback.');
})().catch(error=>{console.error(error);process.exitCode=1;});
