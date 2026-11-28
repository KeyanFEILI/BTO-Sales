const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {test} = require('node:test');

const html = fs.readFileSync(path.join(__dirname, '../skills/prospect/assets/questionnaire.html'), 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
const context = {module: {exports: {}}};
vm.runInNewContext(script, context);
const {validate, employeeSelection, buildPrompt} = context.module.exports;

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

test('submission preserves all values, including multiple selections and blank optional fields', () => {
  const brief = {kind:'bto_prospecting_brief', services:['AI Act','Data & AI Strategy'],
    geographyOverride:'Frankfurt', presence:'Local office', minRevenueEUR:100e6,
    maxRevenueEUR:500e6, employeeBands:['Under 250','250–999'],
    companyNames:'Fictional Subsidiary GmbH', contactLevels:[], specificRoles:'Business Analyst'};
  const prompt = buildPrompt(brief);
  assert.deepEqual(JSON.parse(prompt.slice(prompt.indexOf('\n\n') + 2)), brief);
  assert.match(prompt, /Stage 1 only/);
  assert.match(prompt, /wait for my company approval/);
  const blanks = {...brief, geographyOverride:'', companyNames:'', specificRoles:''};
  assert.deepEqual(JSON.parse(buildPrompt(blanks).split('\n\n').slice(1).join('\n\n')), blanks);
});
