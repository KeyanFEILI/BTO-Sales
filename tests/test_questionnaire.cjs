const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {test} = require('node:test');

const html = fs.readFileSync(path.join(__dirname, '../skills/company-finder/assets/questionnaire.html'), 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
const context = {module: {exports: {}}};
vm.runInNewContext(script, context);
const {validate, employeeSelection, buildPrompt} = context.module.exports;

// A small DOM adapter runs the packaged script without adding a browser dependency.
function openForm(initial, saved) {
  const controls = [];
  const attributes = tag => Object.fromEntries([...tag.matchAll(/([\w-]+)="([^"]*)"/g)]
    .map(([,name,value]) => [name, value.replaceAll('&amp;', '&')]));
  for (const [tag] of html.matchAll(/<input\b[^>]*>/g)) {
    const attrs = attributes(tag);
    controls.push({...attrs, value:attrs.value || '', checked:/\schecked(?:\s|>)/.test(tag)});
  }
  for (const [,tag,body] of html.matchAll(/(<select\b[^>]*>)([\s\S]*?)<\/select>/g)) {
    const options = [...body.matchAll(/<option\b[^>]*>/g)].map(([option]) =>
      ({...attributes(option), selected:/\sselected(?:\s|>)/.test(option)}));
    controls.push({...attributes(tag), options, value:(options.find(x => x.selected) || options[0]).value});
  }
  for (const [tag] of html.matchAll(/<textarea\b[^>]*>/g)) controls.push({...attributes(tag), value:''});
  const formEvents = {}, windowEvents = {};
  const form = {
    elements:{namedItem:name => controls.find(x => x.name === name)},
    querySelectorAll:selector => controls.filter(x => x.name === selector.match(/name="([^"]+)"/)[1]),
    addEventListener:(name, handler) => {formEvents[name] = handler;}
  };
  const error = {hidden:true, textContent:''}, status = {}, submit = {disabled:false};
  const root = {querySelector:selector => ({form, '[data-error]':error, '[data-status]':status,
    'button[type="submit"]':submit})[selector]};
  const window = {
    openai:{widgetState:{modelContent:saved}, setWidgetState:() => Promise.resolve()},
    addEventListener:(name, handler) => {windowEvents[name] = handler;}
  };
  vm.runInNewContext(script, {window, document:{getElementById:id =>
    id === 'bto-prospect-mcq' ? root : {textContent:JSON.stringify(initial)}}});
  return {
    async submit() {
      let message;
      window.openai.sendFollowUpMessage = async payload => { message = payload; };
      await formEvents.submit({preventDefault() {}});
      return message;
    },
    value:name => form.elements.namedItem(name).value,
    selected:name => controls.filter(x => x.name === name && x.checked).map(x => x.value),
    changeRadio(name, value) {
      controls.filter(x => x.name === name).forEach(x => {x.checked = x.value === value;});
      formEvents.change({target:controls.find(x => x.name === name && x.value === value)});
    },
    type(name, value) {
      const target = form.elements.namedItem(name);
      target.value = value;
      formEvents.input({target});
    },
    restore:state => windowEvents['openai:set_globals']({detail:{globals:{widgetState:{modelContent:state}}}})
  };
}

test('a saved brief submits to Company Finder with its original choices', async () => {
  const saved = {kind:'bto_prospecting_brief', services:['AI Act'], geographyOverride:'Berlin',
    minRevenueEUR:100e6, maxRevenueEUR:500e6};
  const form = openForm({}, saved);
  const {prompt} = await form.submit();
  assert.ok(prompt.startsWith('Use $company-finder '));
  const sent = JSON.parse(prompt.slice(prompt.indexOf('\n\n') + 2));
  for (const [field, value] of Object.entries(saved)) assert.deepEqual(sent[field], value);
});

test('a service is required and every supported revenue endpoint is inclusive', () => {
  assert.ok(validate({services: [], minRevenueEUR: 100e6, maxRevenueEUR: null}));
  for (const revenue of [250e6, 500e6, 1e9, 2e9, 4e9]) {
    assert.equal(validate({services: ['AI Act'], minRevenueEUR: revenue, maxRevenueEUR: revenue}), '');
  }
  assert.ok(validate({services: ['AI Act'], minRevenueEUR: 500e6, maxRevenueEUR: 250e6}));
  assert.equal(validate({services: ['AI Act'], minRevenueEUR: 4e9, maxRevenueEUR: null}), '');
});

test('employee bands are a union and Any removes restriction', () => {
  assert.deepEqual(Array.from(employeeSelection(['250–999', '10,000+', '250–999'])), ['250–999', '10,000+']);
  assert.deepEqual(Array.from(employeeSelection(['Any', '10,000+'])), ['Any']);
  assert.deepEqual(Array.from(employeeSelection([])), ['Any']);
});

test('PMO can be selected with another service and retained in the submitted brief', () => {
  const pmo = 'PMO / Project & Programme Management';
  const brief = {kind:'bto_prospecting_brief', services:['Data & AI Strategy', pmo],
    minRevenueEUR:100e6, maxRevenueEUR:null, specificRoles:'BA Team Lead, Project Portfolio Manager'};
  const form = openForm(brief);
  assert.deepEqual(form.selected('services'), brief.services);
  assert.equal(form.value('specificRoles'), brief.specificRoles);
  assert.equal(validate(brief), '');
  const prompt = buildPrompt(brief);
  assert.deepEqual(JSON.parse(prompt.slice(prompt.indexOf('\n\n') + 2)), brief);
  assert.match(prompt, /two verified LinkedIn contacts per relevant company/);
  assert.match(prompt, /one copyable Markdown table directly in chat/);
  assert.doesNotMatch(prompt, /Stage 1 only|wait for my company approval/);
});

test('a saved PMO-only selection restores without selecting other services', () => {
  const pmo = 'PMO / Project & Programme Management';
  const form = openForm({kind:'bto_prospecting_brief', services:['AI Act']},
    {kind:'bto_prospecting_brief', services:[pmo]});
  assert.deepEqual(form.selected('services'), [pmo]);
});

test('submission preserves all values, including multiple selections and blank optional fields', () => {
  const brief = {kind:'bto_prospecting_brief', services:['AI Act','Data & AI Strategy'],
    geographyOverride:'Frankfurt', presence:'Local office', minRevenueEUR:100e6,
    maxRevenueEUR:500e6, employeeBands:['Under 250','250–999'],
    companyNames:'Fictional Subsidiary GmbH', contactLevels:[], specificRoles:'Business Analyst'};
  const prompt = buildPrompt(brief);
  assert.deepEqual(JSON.parse(prompt.slice(prompt.indexOf('\n\n') + 2)), brief);
  assert.match(prompt, /two verified LinkedIn contacts per relevant company/);
  assert.match(prompt, /one copyable Markdown table directly in chat/);
  assert.doesNotMatch(prompt, /Stage 1 only|wait for my company approval/);
  const blanks = {...brief, geographyOverride:'', companyNames:'', specificRoles:''};
  assert.deepEqual(JSON.parse(buildPrompt(blanks).split('\n\n').slice(1).join('\n\n')), blanks);
});

test('partial saved choices preserve explicit prefills for fields they do not contain', () => {
  const form = openForm({kind:'bto_prospecting_brief', services:['AI Act'], presence:'Headquarters',
    geographyOverride:'Luxembourg', contactLevels:[], specificRoles:'Business Analyst'},
    {kind:'bto_prospecting_brief', services:['Data & AI Strategy']});
  assert.deepEqual(form.selected('services'), ['Data & AI Strategy']);
  assert.deepEqual(form.selected('presence'), ['Headquarters']);
  assert.equal(form.value('geographyOverride'), 'Luxembourg');
  assert.equal(form.value('specificRoles'), 'Business Analyst');
  assert.deepEqual(form.selected('contactLevels'), []);
});

test('late host restoration cannot overwrite a choice the user has already changed', () => {
  const form = openForm({kind:'bto_prospecting_brief', services:['AI Act'], presence:'Headquarters'});
  form.changeRadio('presence', 'Local office');
  form.restore({kind:'bto_prospecting_brief', presence:'Headquarters'});
  assert.deepEqual(form.selected('presence'), ['Local office']);
});

test('typing an optional field is protected from late host state before blur', () => {
  const form = openForm({kind:'bto_prospecting_brief', geographyOverride:'Luxembourg'});
  form.type('geographyOverride', 'Luxembourg City');
  form.restore({kind:'bto_prospecting_brief', geographyOverride:'Germany'});
  assert.equal(form.value('geographyOverride'), 'Luxembourg City');
});

test('same-form saved edits and explicit blank optional values restore before interaction', () => {
  const form = openForm({kind:'bto_prospecting_brief', presence:'Headquarters', geographyOverride:'Berlin'},
    {kind:'bto_prospecting_brief', presence:'Local office', geographyOverride:'',
      services:['AI Act'], contactLevels:[], specificRoles:'Project Manager'});
  assert.deepEqual(form.selected('presence'), ['Local office']);
  assert.equal(form.value('geographyOverride'), '');
  assert.equal(form.value('specificRoles'), 'Project Manager');
  form.restore({kind:'bto_prospecting_brief', companyNames:'Fictional Company GmbH'});
  assert.deepEqual(form.selected('presence'), ['Local office']);
  assert.equal(form.value('companyNames'), 'Fictional Company GmbH');
});
