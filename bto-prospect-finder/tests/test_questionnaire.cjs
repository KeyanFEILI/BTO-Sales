/* Exercise the actual shipped form script without browser/network dependencies. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const os = require('node:os');

const root = path.resolve(__dirname, '..');
const directory = fs.mkdtempSync(path.join(process.env.TMPDIR || os.tmpdir(), 'bto-form-'));
try {
  const file = path.join(directory, 'questionnaire.html');
  execFileSync(process.env.PYTHON || 'python', [path.join(root, 'scripts/finder.py'), 'form', '--output', file]);
  const html = fs.readFileSync(file, 'utf8');
  const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
  const elements = new Map();
  class Element {
    constructor() {this.value='';this.textContent='';this.hidden=true;this.disabled=false;this.events={};this.options=[];}
    append(option) {this.options.push(option);}
    addEventListener(name, callback) {this.events[name]=callback;}
    focus() {this.focused=true;}
    select() {this.selected=true;}
    click() {this.clicked=true;}
  }
  const document = {getElementById(id) {if(!elements.has(id))elements.set(id,new Element());return elements.get(id);},createElement(){return new Element();}};
  let copied = '';
  const context = vm.createContext({document,navigator:{clipboard:{writeText:async text=>{copied=text;}}},Blob,URL,setTimeout:callback=>callback(),console});
  vm.runInContext(script,context);
  const element = id=>document.getElementById(id);
  assert.equal(element('country').options.length,4);
  assert.equal(element('service').options.length,3);
  assert.equal(element('company_count').options.length,3);
  assert.match(element('count').textContent,/1,000 matching companies/);
  element('country').value='Barcelona';element('country').events.change();
  assert.match(element('count').textContent,/167 matching companies/);
  element('industry').value='Automotive';element('industry').events.change();
  const matches = vm.runInContext('DATA.companies.filter(r=>matches(r,getBrief())).length',context);
  assert.equal(element('submit').disabled,matches===0);
  element('country').value='Germany';element('country').events.change();
  element('brief').events.submit({preventDefault(){}});
  const brief = JSON.parse(element('payload').value).bto_prospect_finder;
  assert.deepEqual(brief,{country:'Germany',industry:'Automotive',service:'Data & AI Strategy',revenue_range:'All recorded revenue',company_count:15});
  assert.equal(element('result').hidden,false);
  Promise.resolve(element('copy').events.click()).then(()=>{assert.equal(copied,element('payload').value);console.log('PASS: five clickable choices, live match count, submitted JSON and copy action.');});
} finally {
  const expectedParent=path.resolve(process.env.TMPDIR || os.tmpdir());
  assert.ok(path.resolve(directory).startsWith(expectedParent+path.sep) && path.basename(directory).startsWith('bto-form-'));
  fs.rmSync(directory,{recursive:true,force:true});
}
