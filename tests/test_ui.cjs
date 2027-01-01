'use strict';

// Dependency-free UI behavior checks. The real app script runs unchanged;
// only browser primitives and HTTP responses are replaced with local doubles.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const staticRoot = path.join(__dirname, '..', 'static');
const appSource = fs.readFileSync(path.join(staticRoot, 'app.js'), 'utf8');
const html = fs.readFileSync(path.join(staticRoot, 'index.html'), 'utf8');
const savedId = 'a323adc79cc949be8bf87c51a3b569a8';
const sampleId = '00000000000000000000000000000001';
const hostedHealth = { ready: true, hosted: true, produck_configured: true, model_configured: true, model_backend: 'api', retention_hours: 24,
  limits: { session_per_day: 3, ip_per_day: 5, global_per_day: 20, max_active: 1 }, state_persistence: 'ephemeral' };
const hostile = '<img src=x onerror="alert(1)"><script>alert(2)</script> javascript:alert(3)';
const tick = () => new Promise((resolve) => setImmediate(resolve));
async function waitFor(condition, message) {
  for (let attempt = 0; attempt < 100 && !condition(); attempt++) await new Promise((resolve) => setTimeout(resolve, 2));
  assert.ok(condition(), message);
}
const walk = (node) => [node, ...(node.children || []).flatMap(walk)];
const withClass = (node, name) => walk(node).filter((child) => child.className.split(/\s+/).includes(name));

function freeze(value) {
  if (value && typeof value === 'object') {
    Object.values(value).forEach(freeze);
    Object.freeze(value);
  }
  return value;
}

function candidate(overrides = {}) {
  return { id: 'candidate-one', name: 'Observed sample', fit: 'partial', reason: 'The requested resolution needs review.',
    checks: [{ name: 'Time resolution', status: 'reject', detail: 'Only annual dates were observed.' }],
    columns: [], sample_rows: [], evidence: [], limitations: [], ...overrides };
}

function advice(overrides = {}) {
  return { id: 'review-resolution', title: 'Review the requested resolution', reason: 'The sample does not establish daily observations.',
    action: 'Inspect a source with documented daily observations before continuing.', changes_question: false,
    evidence: [{ check: 'Time resolution', status: 'reject', detail: 'Only annual dates were observed.' }], ...overrides };
}

function run(overrides = {}) {
  return { id: savedId, status: 'completed', mode: 'live', question: 'Does this source contain daily observations?',
    request: { question: 'Does this source contain daily observations?', region: 'Delhi', start_date: '2024-01-01',
      end_date: '2024-01-31', required_columns: ['date', 'temperature'], time_grain: 'day' },
    candidates: [candidate({ next_steps: [advice()] })], events: [], usage: {}, next_steps_version: 1,
    next_steps_notice: 'Next steps are derived from recorded checks; no fresh inspection was performed.', ...overrides };
}

function harness({ savedRun = run(), query = `?run=${savedId}`, post,
  health = { ready: true, produck_configured: true, model_configured: true, model_backend: 'api' }, healthError = null, healthStatus = 200,
  publicDemo = false, publicRuns = {}, healthSequence = null, postStatus = 200, postUnreadable = false,
  apiRuns = {}, runSequences = {}, fastPoll = false, clock = null } = {}) {
  const elements = new Map();
  const timers = new Set();
  const calls = [];
  const failures = [];
  const windowListeners = new Map();
  let healthIndex = 0;
  const runIndexes = new Map();

  class Element {
    constructor(tag) {
      this.tagName = tag.toUpperCase(); this.children = []; this._text = ''; this.className = '';
      this.hidden = false; this.disabled = false; this.open = false; this.value = ''; this.defaultValue = ''; this.attributes = {}; this.listeners = new Map();
    }
    get textContent() { return this._text + this.children.map((child) => child.textContent).join(''); }
    set textContent(value) { this._text = String(value); this.children = []; }
    set innerHTML(_) { throw new Error('Unsafe HTML rendering reached the test DOM.'); }
    insertAdjacentHTML() { throw new Error('Unsafe HTML rendering reached the test DOM.'); }
    append(...children) { this.children.push(...children); }
    replaceChildren(...children) { this._text = ''; this.children = children; }
    replaceWith(replacement) { elements.set(this.id, replacement); }
    setAttribute(name, value) { this.attributes[name] = String(value); }
    getAttribute(name) { return this.attributes[name] ?? (typeof this[name] === 'string' ? this[name] : null); }
    removeAttribute(name) { delete this.attributes[name]; delete this[name]; }
    addEventListener(type, listener) {
      if (!this.listeners.has(type)) this.listeners.set(type, []);
      this.listeners.get(type).push(listener);
    }
    dispatch(type) {
      const event = { type, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; } };
      for (const listener of this.listeners.get(type) || []) listener(event);
      return event;
    }
    querySelector(tag) { return walk(this).find((element) => element !== this && element.tagName === tag.toUpperCase()) || null; }
    reportValidity() { return true; }
    scrollIntoView() { this.scrolledIntoView = true; }
    focus() { document.activeElement = this; }
    reset() {
      for (const element of elements.values()) {
        if (['INPUT', 'TEXTAREA', 'SELECT'].includes(element.tagName)) element.value = element.defaultValue;
      }
    }
  }

  for (const match of html.matchAll(/<([a-z][a-z0-9]*)\b([^>]*\bid="([^"]+)"[^>]*)>/gi)) {
    const element = new Element(match[1]); element.id = match[3];
    element.hidden = /\bhidden(?:\s|=|$)/.test(match[2]);
    element.disabled = /\bdisabled(?:\s|=|$)/.test(match[2]);
    element.open = /\bopen(?:\s|=|$)/.test(match[2]);
    element.type = match[2].match(/\btype="([^"]+)"/)?.[1] || '';
    element.defaultValue = match[2].match(/\bvalue="([^"]*)"/)?.[1] || '';
    element.value = element.defaultValue;
    elements.set(element.id, element);
  }
  elements.get('time-grain').value = 'unspecified';
  elements.get('time-grain').defaultValue = 'unspecified';
  elements.get('run-button').append(new Element('span'));
  const document = {
    activeElement: null,
    querySelector(selector) { return selector === 'meta[name="datasetfit-mode"]' && publicDemo ? { content: 'public-demo' } : null; },
    getElementById(id) {
      assert.ok(elements.has(id), `The script referenced a missing HTML id: ${id}`);
      return elements.get(id);
    },
    createElement(tag) { return new Element(tag); },
    createTextNode(text) { const element = new Element('#text'); element.textContent = text; return element; }
  };
  Object.defineProperty(document, 'cookie', { get() { throw new Error('The UI must not read session cookies.'); }, set() { throw new Error('The UI must not write session cookies.'); } });
  const location = new URL(`http://127.0.0.1:8765/${query}#results`);
  const window = {
    location,
    matchMedia() { return { matches: true }; },
    history: { replaceState(_state, _unused, url) { window.location = new URL(url); } },
    addEventListener(name, listener) { windowListeners.set(name, listener); }
  };
  const response = (body, status = 200, unreadable = false) => ({ ok: status < 400, status, async json() {
    if (unreadable) throw new SyntaxError('The hosting proxy returned HTML, not JSON.');
    return body;
  } });
  const context = vm.createContext({
    document, window, URL, URLSearchParams, AbortController, console, TypeError,
    Date: clock ? class extends Date { static now() { return clock(); } } : Date,
    setTimeout(callback, delay) {
      const timer = setTimeout(() => { timers.delete(timer); callback(); }, fastPoll && delay > 0 && delay <= 5000 ? 0 : delay);
      timer.unref(); timers.add(timer); return timer;
    },
    clearTimeout(timer) { clearTimeout(timer); timers.delete(timer); },
    async fetch(url, options = {}) {
      const call = { path: String(url), method: options.method || 'GET', body: options.body ? JSON.parse(options.body) : null, credentials: options.credentials, headers: options.headers || {} };
      calls.push(call);
      const staticRun = call.path.match(/^\/public-data\/runs\/([a-f0-9]{32})\.json$/);
      if (publicDemo && staticRun && call.method === 'GET') {
        const data = publicRuns[staticRun[1]];
        return data === undefined ? response({ detail: 'Captured file unavailable.' }, 404) : response(data);
      }
      if (call.path === '/api/health' && call.method === 'GET') {
        if (healthSequence) {
          let next = healthSequence[Math.min(healthIndex++, healthSequence.length - 1)];
          if (typeof next === 'function') next = await next();
          if (next.error) throw next.error;
          return response(next.body, next.status || 200, next.unreadable);
        }
        if (healthError) throw healthError;
        return response(health, healthStatus);
      }
      const apiRun = call.path.match(/^\/api\/runs\/([a-f0-9]{32})$/);
      if (apiRun && call.method === 'GET' && Object.hasOwn(runSequences, apiRun[1])) {
        const id = apiRun[1]; const sequence = runSequences[id]; const index = runIndexes.get(id) || 0;
        runIndexes.set(id, index + 1);
        let next = sequence[Math.min(index, sequence.length - 1)];
        if (typeof next === 'function') next = await next();
        if (next.error) throw next.error;
        return response(next.body, next.status || 200, next.unreadable);
      }
      if (apiRun && call.method === 'GET' && Object.hasOwn(apiRuns, apiRun[1])) return response(apiRuns[apiRun[1]]);
      if (call.path === `/api/runs/${savedId}` && call.method === 'GET') return response(savedRun);
      if (call.path === '/api/runs' && call.method === 'POST' && post) return response(await post(call.body), postStatus, postUnreadable);
      failures.push(call);
      return response({ detail: 'Unexpected test request.' }, 500);
    }
  });
  vm.runInContext(appSource, context, { filename: 'static/app.js' });
  return {
    calls, failures, element: (id) => document.getElementById(id),
    get location() { return new URL(window.location.href); },
    get focusedElement() { return document.activeElement; },
    request(path, options) { return context.request(path, options); },
    dispatch(id, event) { return document.getElementById(id).dispatch(event); },
    dispose() { windowListeners.get('pagehide')?.(); for (const timer of timers) clearTimeout(timer); },
  };
}

test('captured replay and advice are read-only, bounded, and render hostile text literally', async (t) => {
  const saved = freeze(run({ next_steps_notice: hostile, candidates: [candidate({ next_steps:
    Array.from({ length: 6 }, (_, index) => advice({ title: hostile, reason: hostile, action: hostile,
      changes_question: index === 0, evidence: [{ check: hostile, status: '<script>', detail: hostile }] })) })] }));
  const before = JSON.stringify(saved);
  const ui = harness({ savedRun: saved }); t.after(() => ui.dispose());
  await tick();

  assert.deepEqual(ui.calls.map(({ path, method }) => [path, method]), [['/api/health', 'GET'], [`/api/runs/${savedId}`, 'GET']]);
  assert.deepEqual(ui.failures, []);
  assert.equal(JSON.stringify(saved), before, 'Displaying advice must not change captured facts.');
  assert.equal(ui.element('question').value, saved.request.question, 'A suggested alternative must not replace the original brief.');
  assert.equal(ui.element('run-label').textContent, 'LIVE AUDIT · CAPTURED REPLAY');
  const options = withClass(ui.element('candidates'), 'next-step');
  assert.equal(options.length, 4);
  assert.equal(withClass(options[0], 'next-step-scope')[0].textContent, 'Would change the question');
  assert.equal(withClass(options[1], 'next-step-scope')[0].textContent, 'Inspect with the current question');
  for (const option of options) {
    assert.equal(option.querySelector('h5').textContent, hostile);
    assert.equal(withClass(option, 'next-step-reason')[0].textContent, hostile);
    assert.equal(withClass(option, 'next-step-action')[0].querySelector('p').textContent, hostile);
    const evidence = withClass(option, 'next-step-evidence')[0];
    assert.equal(evidence.querySelector('strong').textContent, hostile);
    assert.equal(evidence.querySelector('p').textContent, hostile);
    assert.ok(!walk(option).some((node) => ['IMG', 'SCRIPT', 'IFRAME', 'A', 'BUTTON', 'FORM'].includes(node.tagName)));
    assert.equal(withClass(option, 'next-step-check-status')[0].textContent, 'Unverified');
    for (const disclosure of walk(option).filter((node) => node.tagName === 'SUMMARY')) disclosure.dispatch('click');
  }
  assert.equal(ui.element('next-steps-notice').textContent, hostile);
  assert.equal(ui.element('next-steps-notice').hidden, false);
  await tick();
  assert.equal(ui.calls.filter((call) => call.method === 'POST').length, 0, 'Reading or expanding advice must not create a run.');
});

test('actual demo and submit handlers clear stale advice immediately and POST only after explicit actions', async (t) => {
  const pending = [];
  const ui = harness({ post: (body) => new Promise((resolve) => pending.push({ body, resolve })) });
  t.after(() => ui.dispose()); await tick();
  assert.equal(ui.element('next-steps-notice').hidden, false);
  assert.equal(withClass(ui.element('candidates'), 'next-steps').length, 1);

  ui.dispatch('demo-button', 'click');
  assert.equal(pending.length, 1);
  assert.equal(pending[0].body.mode, 'demo');
  assert.equal(pending[0].body.time_grain, 'day');
  assert.equal(ui.element('next-steps-notice').hidden, true);
  assert.equal(ui.element('next-steps-notice').textContent, '');
  assert.equal(ui.element('candidates').children.length, 0);
  assert.equal(ui.element('replay-banner').hidden, true);
  pending[0].resolve(run({ id: 'b'.repeat(32), mode: 'demo', next_steps_notice: 'Fixture advice, with no live inspection.' }));
  await tick();
  assert.equal(ui.element('next-steps-notice').textContent, 'Fixture advice, with no live inspection.');

  ui.element('question').value = 'Find monthly observations for the original region.';
  ui.element('time-grain').value = 'month';
  const submitted = ui.dispatch('audit-form', 'submit');
  assert.equal(submitted.defaultPrevented, true);
  assert.equal(pending.length, 2);
  assert.equal(pending[1].body.mode, 'live');
  assert.equal(pending[1].body.time_grain, 'month');
  assert.equal(pending[1].body.question, 'Find monthly observations for the original region.');
  assert.equal(ui.element('next-steps-notice').hidden, true);
  assert.equal(ui.element('next-steps-notice').textContent, '');
  assert.equal(ui.element('candidates').children.length, 0);
  pending[1].resolve(run({ id: 'c'.repeat(32), candidates: [candidate({ next_steps: [] })], next_steps_notice: '' }));
  await tick();
  assert.equal(withClass(ui.element('candidates'), 'next-steps').length, 0);
  assert.equal(ui.calls.filter((call) => call.method === 'POST').length, 2);
  assert.deepEqual(ui.failures, []);
});

test('empty or malformed advice stays absent while recorded sample checks remain visible', async (t) => {
  const ui = harness({ savedRun: run({ next_steps_notice: '  ', candidates: [
    candidate({ next_steps: [] }), candidate({ next_steps: [null, {}, 'unexpected', { title: '  ' }] }), candidate()
  ] }) });
  t.after(() => ui.dispose()); await tick();
  assert.equal(withClass(ui.element('candidates'), 'next-steps').length, 0);
  assert.equal(withClass(ui.element('candidates'), 'check-list').length, 3);
  assert.equal(ui.element('next-steps-notice').hidden, true);
  assert.equal(ui.element('next-steps-notice').textContent, '');
  assert.ok(ui.calls.every((call) => call.method === 'GET'));
  assert.deepEqual(ui.failures, []);
});

test('an invalid replay link never starts or fetches an audit', async (t) => {
  const ui = harness({ query: '?run=%3Cscript%3E' }); t.after(() => ui.dispose()); await tick();
  assert.deepEqual(ui.calls.map(({ path, method }) => [path, method]), [['/api/health', 'GET']]);
  assert.equal(ui.element('form-error').hidden, false);
  assert.match(ui.element('form-error').textContent, /saved-run link is invalid/);
  assert.deepEqual(ui.failures, []);
});

test('Start a new audit clears the saved example locally, preserves unrelated URL state, and permits an edited submission', async (t) => {
  const saved = freeze(run({ mode: 'demo', status: 'partial', error: 'One sample was unavailable.', candidates: [candidate({
    columns: ['date', 'temperature'], sample_rows: [{ date: '2024-01-01', temperature: 18 }], next_steps: [advice()]
  })] }));
  const before = JSON.stringify(saved);
  const posted = [];
  const ui = harness({ savedRun: saved, query: `?campaign=judge&run=${savedId}&view=compact&campaign=second`,
    post: (body) => { posted.push(body); return run({ id: 'd'.repeat(32), question: body.question, request: body }); } });
  t.after(() => ui.dispose()); await tick();

  assert.equal(ui.element('new-audit-button').type, 'button', 'Reset must not implicitly submit the form.');
  assert.equal(ui.element('new-audit-button').disabled, false);
  assert.equal(ui.element('replay-banner').hidden, false);
  assert.equal(ui.element('demo-banner').hidden, false);
  assert.equal(ui.element('run-error').hidden, false);
  assert.ok(ui.element('report-download').getAttribute('href'));
  assert.ok(ui.element('loader-download').getAttribute('href'));
  // Produce a real form validation error without starting an audit.
  ui.element('start-date').value = '2024-02-01';
  ui.dispatch('audit-form', 'submit');
  assert.equal(ui.element('form-error').hidden, false);
  const beforeResetCalls = ui.calls.length;

  ui.dispatch('new-audit-button', 'click');
  for (const id of ['question', 'region', 'start-date', 'end-date', 'columns']) assert.equal(ui.element(id).value, '', `${id} should start blank.`);
  assert.equal(ui.element('time-grain').value, 'unspecified');
  for (const id of ['results', 'replay-banner', 'demo-banner', 'next-steps-notice', 'form-error', 'run-error']) assert.equal(ui.element(id).hidden, true, `${id} should not retain visible prior state.`);
  for (const id of ['next-steps-notice', 'form-error', 'run-error']) assert.equal(ui.element(id).textContent, '');
  assert.equal(ui.element('candidates').children.length, 0);
  for (const id of ['report-download', 'loader-download']) {
    assert.equal(ui.element(id).hidden, true);
    assert.equal(ui.element(id).getAttribute('href'), null, 'Old downloads must not remain attached to a fresh question.');
  }
  assert.equal(ui.location.searchParams.has('run'), false);
  assert.deepEqual(ui.location.searchParams.getAll('campaign'), ['judge', 'second']);
  assert.equal(ui.location.searchParams.get('view'), 'compact');
  assert.equal(ui.location.hash, '#workspace');
  assert.equal(ui.focusedElement, ui.element('question'));
  await tick();
  assert.equal(ui.calls.length, beforeResetCalls, 'Reset must not fetch, replay, or submit any audit.');
  assert.equal(JSON.stringify(saved), before);

  ui.element('question').value = 'Which datasets contain monthly rainfall observations?';
  ui.dispatch('audit-form', 'submit');
  await tick();
  assert.equal(posted.length, 1);
  assert.equal(posted[0].question, 'Which datasets contain monthly rainfall observations?');
  assert.equal(posted[0].mode, 'live');
  assert.equal(posted[0].region, '');
  assert.equal(posted[0].time_grain, 'unspecified');
  assert.equal(ui.element('results').hidden, false);
  assert.equal(ui.element('replay-banner').hidden, true);
  assert.equal(ui.location.searchParams.get('run'), 'd'.repeat(32));
  assert.deepEqual(ui.failures, []);
});

test('Start a new audit is disabled while a requested audit is busy and cannot discard it', async (t) => {
  let finish;
  const ui = harness({ query: '', post: (body) => new Promise((resolve) => { finish = () => resolve(run({ id: 'e'.repeat(32), mode: body.mode })); }) });
  t.after(() => ui.dispose()); await tick();
  ui.dispatch('demo-button', 'click');
  assert.equal(ui.element('new-audit-button').disabled, true);
  const question = ui.element('question').value;
  const calls = ui.calls.length;
  // Also exercise the handler's guard directly, beyond the native disabled control.
  ui.dispatch('new-audit-button', 'click');
  assert.equal(ui.element('question').value, question);
  assert.equal(ui.element('results').hidden, false);
  assert.equal(ui.calls.length, calls);
  finish(); await tick();
  assert.equal(ui.element('new-audit-button').disabled, false);
  assert.equal(ui.element('run-question').textContent, run().question);
  assert.deepEqual(ui.failures, []);
});

for (const scenario of [
  { name: 'configured Codex', health: { ready: true, produck_configured: true, model_configured: true, model_backend: 'codex', codex_configured: true }, ready: true, detail: /Codex/i, availability: /ready|available|configured/i },
  { name: 'configured API', health: { ready: true, produck_configured: true, model_configured: true, model_backend: 'api' }, ready: true, detail: /API|model/i, availability: /ready|available|configured/i },
  { name: 'missing configuration', health: { ready: false, produck_configured: false, model_configured: false, model_backend: 'api' }, ready: false, detail: /key|configur|setup|credential/i, availability: /demo|replay|setup|configur/i },
  { name: 'unreachable server', healthError: new TypeError('Connection unavailable'), ready: false, detail: /server|connect|unavailable/i, availability: /unavailable|offline|cannot|could not|server|connect/i }
]) {
  test(`Setup details stays collapsed and availability stays concise for ${scenario.name}`, async (t) => {
    const ui = harness({ query: '', health: scenario.health, healthError: scenario.healthError });
    t.after(() => ui.dispose()); await tick();
    const setup = ui.element('setup-details');
    assert.equal(setup.tagName, 'DETAILS');
    assert.equal(setup.open, false);
    const markup = html.match(/<details\b([^>]*\bid="setup-details"[^>]*)>([\s\S]*?)<\/details>/i);
    assert.ok(markup, 'Setup must use a native details element.');
    assert.doesNotMatch(markup[1], /\bopen(?:\s|=|$)/);
    assert.match(markup[2], /id="configuration-note"/);
    assert.doesNotMatch(markup[2], /id="availability-message"/, 'The brief availability status must stay outside the collapsed details.');
    assert.match(ui.element('configuration-note').textContent, scenario.detail);
    const availability = ui.element('availability-message');
    assert.equal(availability.hidden, false);
    assert.match(availability.textContent, scenario.availability);
    assert.ok(availability.textContent.length <= 160, 'Availability should be a short status, not setup instructions.');
    assert.doesNotMatch(availability.textContent, /Codex|MODEL_|API key|ChatGPT login/i);
    assert.equal(ui.element('run-button').disabled, !scenario.ready);
    assert.deepEqual(ui.calls.map(({ path, method }) => [path, method]), [['/api/health', 'GET']]);
    assert.deepEqual(ui.failures, []);
  });
}

test('public mode exposes replay availability without backend requests or live controls', async (t) => {
  const ui = harness({ publicDemo: true, query: '' }); t.after(() => ui.dispose()); await tick();
  assert.equal(ui.element('public-demo-banner').hidden, false);
  assert.match(ui.element('availability-message').textContent, /Public demo.*New questions cannot run/i);
  assert.match(ui.element('configuration-note').textContent, /Editing a question does not execute it/i);
  assert.equal(ui.element('setup-details').open, false);
  assert.equal(ui.element('run-button').disabled, true);
  assert.equal(ui.element('demo-button').disabled, false);
  assert.equal(ui.element('retry-connection-button').hidden, true);
  assert.equal(ui.element('hosted-session-note').hidden, true);
  assert.deepEqual(ui.calls, [], 'Public health is a local capability declaration, not an API request.');
});

test('public replay restores inputs and static downloads, reset stays local, and demo opens only the fixed fixture', async (t) => {
  const captured = freeze(run({ candidates: [candidate({ columns: ['date'], sample_rows: [{ date: '2024-01-01' }], next_steps: [advice()] })] }));
  const fixedQuestion = 'Can I analyze daily temperatures in Delhi in January 2024 with population context?';
  const sample = freeze(run({ id: sampleId, mode: 'demo', question: fixedQuestion,
    request: { question: fixedQuestion, region: 'Delhi', start_date: '2024-01-01', end_date: '2024-01-31', required_columns: ['date', 'city', 'temperature', 'population'], time_grain: 'day' },
    candidates: [candidate({ columns: ['date'], sample_rows: [{ date: '2024-01-01' }], next_steps: [advice()] })] }));
  const before = JSON.stringify(captured);
  const ui = harness({ publicDemo: true, query: `?run=${savedId}&from=judge`, publicRuns: { [savedId]: captured, [sampleId]: sample } });
  t.after(() => ui.dispose()); await tick();
  assert.deepEqual(ui.calls.map(({ path, method }) => [path, method]), [[`/public-data/runs/${savedId}.json`, 'GET']]);
  assert.equal(ui.element('question').value, captured.request.question);
  assert.equal(ui.element('region').value, 'Delhi');
  assert.equal(ui.element('time-grain').value, 'day');
  assert.equal(ui.element('report-download').href, `/public-data/runs/${savedId}.md`);
  assert.equal(ui.element('loader-download').href, `/public-data/runs/${savedId}.py`);
  assert.equal(ui.element('run-label').textContent, 'LIVE AUDIT · CAPTURED REPLAY');

  ui.dispatch('new-audit-button', 'click');
  assert.equal(ui.element('question').value, '');
  assert.equal(ui.element('results').hidden, true);
  assert.equal(ui.element('report-download').getAttribute('href'), null);
  assert.equal(ui.element('loader-download').getAttribute('href'), null);
  assert.equal(ui.location.searchParams.get('from'), 'judge');
  assert.equal(ui.location.searchParams.has('run'), false);
  assert.equal(ui.focusedElement, ui.element('question'));
  ui.element('question').value = 'An entirely different question that must not execute.';
  ui.dispatch('audit-form', 'submit'); await tick();
  assert.equal(ui.calls.length, 1);
  assert.equal(ui.element('question').value, 'An entirely different question that must not execute.');
  assert.match(ui.element('form-error').textContent, /cannot be executed in this public demo/i);

  ui.dispatch('demo-button', 'click'); await tick();
  assert.equal(ui.element('question').value, fixedQuestion);
  assert.equal(ui.element('run-question').textContent, fixedQuestion);
  assert.equal(ui.element('run-label').textContent, 'FIXTURE DEMO · CAPTURED REPLAY');
  assert.equal(ui.element('demo-banner').hidden, false);
  assert.equal(ui.element('run-button').disabled, true);
  assert.equal(ui.element('report-download').href, `/public-data/runs/${sampleId}.md`);
  assert.equal(ui.element('loader-download').href, `/public-data/runs/${sampleId}.py`);
  assert.deepEqual(ui.calls.map(({ path, method }) => [path, method]), [[`/public-data/runs/${savedId}.json`, 'GET'], [`/public-data/runs/${sampleId}.json`, 'GET']]);
  assert.equal(JSON.stringify(captured), before);
  assert.deepEqual(ui.failures, []);
});

test('public request routing rejects unknown IDs, arbitrary paths, bodies, and every POST before fetching', async (t) => {
  const ui = harness({ publicDemo: true, query: '' }); t.after(() => ui.dispose()); await tick();
  for (const route of ['/api/runs/' + 'f'.repeat(32), '/api/runs/293199812b1c45b282d2a6c13091437e', '/api/runs/../../secrets', `/api/runs/${savedId}?refresh=1`, '/api/health?token=x', '/private/config', 'https://example.com/api/runs/' + savedId]) {
    await assert.rejects(ui.request(route), /not included in this public demo/i);
  }
  for (const options of [{ method: 'POST', body: JSON.stringify({ mode: 'live', question: 'New research' }) }, { method: 'POST', body: JSON.stringify({ mode: 'demo' }) }, { method: 'PATCH' }, { method: 42 }, { method: 'GET', body: '{}' }]) {
    await assert.rejects(ui.request('/api/runs', options), /cannot run new audits/i);
  }
  assert.deepEqual(ui.calls, []);
  assert.deepEqual(ui.failures, []);
});

test('public Delhi replay retains its partial result and cannot offer an uninspected loader', async (t) => {
  const id = 'cd11d3da3d4444a2a9478a4ae0505288';
  const saved = freeze(run({ id, status: 'partial', error: 'The public sample could not be fetched.',
    candidates: [candidate({ fit: 'unknown', sample_rows: [], next_steps: [advice()] })] }));
  const ui = harness({ publicDemo: true, query: `?run=${id}`, publicRuns: { [id]: saved } });
  t.after(() => ui.dispose()); await tick();
  assert.equal(ui.element('run-status').textContent, 'Partial results');
  assert.equal(ui.element('run-error').textContent, saved.error);
  assert.equal(ui.element('report-download').href, `/public-data/runs/${id}.md`);
  assert.equal(ui.element('loader-download').hidden, true);
  assert.equal(ui.element('loader-download').getAttribute('href'), null);
  assert.deepEqual(ui.calls.map(({ path, method }) => [path, method]), [[`/public-data/runs/${id}.json`, 'GET']]);
});

test('public replay rejects mismatched or unfinished static records instead of polling them', async (t) => {
  for (const invalid of [null, run({ id: 'f'.repeat(32) }), run({ status: 'running' }), run({ mode: 'demo' })]) {
    const ui = harness({ publicDemo: true, query: '', publicRuns: { [savedId]: invalid } });
    t.after(() => ui.dispose()); await tick();
    await assert.rejects(ui.request(`/api/runs/${savedId}`), /captured audit file could not be validated/i);
    assert.equal(ui.calls.length, 1);
    assert.equal(ui.calls[0].method, 'GET');
    assert.deepEqual(ui.failures, []);
  }
});

test('terminal audits retain an exportable report even when discovery failed or found no candidates', async (t) => {
  for (const status of ['completed', 'partial', 'failed']) {
    const ui = harness({ savedRun: run({ status, candidates: [], error: status === 'failed' ? 'No usable sources were returned.' : null }) });
    t.after(() => ui.dispose()); await tick();
    assert.equal(ui.element('report-download').hidden, false, `${status} should retain its trace and findings report.`);
    assert.equal(ui.element('report-download').href, `/api/runs/${savedId}/report`);
    assert.equal(ui.element('loader-download').hidden, true, 'A report must not imply an inspected sample exists.');
    assert.equal(ui.element('loader-download').getAttribute('href'), null);
    assert.ok(ui.calls.every((call) => call.method === 'GET'));
    assert.deepEqual(ui.failures, []);
  }
});

test('unfinished or unidentified runs never offer report or loader downloads', async (t) => {
  for (const saved of [run({ status: 'pending', candidates: [] }), run({ status: 'running', candidates: [] }), run({ id: undefined, status: 'failed', candidates: [] })]) {
    const ui = harness({ savedRun: saved }); t.after(() => ui.dispose()); await tick();
    for (const id of ['report-download', 'loader-download']) {
      assert.equal(ui.element(id).hidden, true);
      assert.equal(ui.element(id).getAttribute('href'), null);
    }
    assert.deepEqual(ui.failures, []);
  }
});

test('the bounded Bike preview exposes requested fields beyond the first ten columns', async (t) => {
  const columns = ['instant', 'dteday', 'season', 'yr', 'mnth', 'holiday', 'weekday', 'workingday', 'weathersit', 'temp', 'atemp', 'hum', 'windspeed', 'casual', 'registered', 'cnt'];
  const row = Object.fromEntries(columns.map((column, index) => [column, index]));
  Object.assign(row, { dteday: '2011-01-01', cnt: 985, hum: 0.805833, windspeed: 0.160446 });
  const ui = harness({ savedRun: run({ candidates: [candidate({ columns, sample_rows: Array.from({ length: 7 }, () => ({ ...row })) })] }) });
  t.after(() => ui.dispose()); await tick();
  const table = ui.element('candidates').querySelector('table');
  const headers = walk(table).filter((node) => node.tagName === 'TH').map((node) => node.textContent);
  assert.deepEqual(headers, columns);
  const body = table.querySelector('tbody');
  assert.equal(body.children.length, 5);
  for (const column of ['cnt', 'hum', 'windspeed']) assert.equal(body.children[0].children[headers.indexOf(column)].textContent, String(row[column]));
  assert.equal(withClass(ui.element('candidates'), 'sample-table-wrap').length, 1);
  assert.match(withClass(ui.element('candidates'), 'sample-note')[0].textContent, /5 rows and 60 columns.*Scroll horizontally/);
  assert.deepEqual(ui.failures, []);
});

test('an oversized hostile preview remains text-only and bounded to sixty columns and five rows', async (t) => {
  const columns = Array.from({ length: 80 }, (_, index) => index === 35 ? hostile : `field_${index}`);
  const row = Object.fromEntries(columns.map((column) => [column, hostile]));
  const ui = harness({ savedRun: run({ candidates: [candidate({ columns, sample_rows: Array.from({ length: 9 }, () => ({ ...row })) })] }) });
  t.after(() => ui.dispose()); await tick();
  const table = ui.element('candidates').querySelector('table');
  const headers = walk(table).filter((node) => node.tagName === 'TH');
  assert.equal(headers.length, 60);
  assert.equal(headers[35].textContent, hostile);
  assert.equal(headers.at(-1).textContent, 'field_59');
  assert.equal(table.querySelector('tbody').children.length, 5);
  assert.equal(walk(table).filter((node) => node.tagName === 'TD').length, 300);
  assert.ok(!walk(table).some((node) => ['IMG', 'SCRIPT', 'IFRAME', 'A', 'BUTTON'].includes(node.tagName)));
  assert.deepEqual(ui.failures, []);
});

test('hosted judges can submit and poll one session run with explicit limits and provider disclosure', async (t) => {
  const id = 'f'.repeat(32);
  const question = 'Which public datasets describe monthly Delhi rainfall?';
  const complete = run({ id, question, request: { question, time_grain: 'month' } });
  const ui = harness({ query: '', health: hostedHealth, fastPoll: true,
    post: (brief) => run({ id, status: 'running', question: brief.question, request: brief, candidates: [] }), apiRuns: { [id]: complete } });
  t.after(() => ui.dispose()); await tick();
  assert.equal(ui.element('run-button').disabled, false);
  assert.match(ui.element('connection-text').textContent, /configured/i);
  assert.match(ui.element('availability-message').textContent, /own public-data question.*4 minutes.*limited/i);
  assert.equal(ui.element('hosted-session-note').hidden, false);
  assert.equal(ui.element('setup-details').open, false);
  const details = ui.element('configuration-note').textContent;
  for (const phrase of ['Produck', 'downstream providers', 'avoid sensitive', 'Gemini', 'improve Google products', '3/session/day', '5/IP/day', '20 total/day', '1 active', 'at most 24 hours', 'daily counters reset']) assert.ok(details.includes(phrase), phrase);
  assert.match(details, /Configuration does not verify authentication/);

  ui.element('question').value = question;
  ui.element('time-grain').value = 'month';
  ui.dispatch('audit-form', 'submit');
  await new Promise((resolve) => setTimeout(resolve, 25));
  assert.equal(ui.calls.filter((call) => call.method === 'POST').length, 1);
  assert.equal(ui.calls.filter((call) => call.path === `/api/runs/${id}`).length, 1);
  assert.ok(ui.calls.every((call) => call.credentials === 'same-origin'));
  assert.ok(ui.calls.every((call) => !Object.keys(call.headers).some((name) => /authorization|api.key|cookie/i.test(name))));
  assert.equal(ui.element('run-status').textContent, 'Complete');
  assert.equal(ui.element('run-access-note').hidden, false);
  assert.match(ui.element('run-access-note').textContent, /browser session.*will not open in another browser/);
  assert.equal(ui.element('report-download').href, `/api/runs/${id}/report`);
  assert.deepEqual(ui.failures, []);
});

test('cold-start Retry connection only checks health, preserves the draft, and guards duplicate retries', async (t) => {
  let wake;
  const ui = harness({ query: '', healthSequence: [{ status: 503, body: { detail: 'The free service is waking up.' } }, () => new Promise((resolve) => { wake = resolve; })] });
  t.after(() => ui.dispose()); await tick();
  ui.element('question').value = 'Keep this draft during the cold start.';
  assert.match(ui.element('availability-message').textContent, /unavailable or still waking up/i);
  assert.equal(ui.element('run-button').disabled, true);
  assert.equal(ui.element('demo-button').disabled, true);
  assert.equal(ui.element('retry-connection-button').hidden, false);
  assert.equal(ui.element('retry-connection-button').type, 'button');
  ui.dispatch('retry-connection-button', 'click');
  ui.dispatch('retry-connection-button', 'click');
  assert.equal(ui.element('retry-connection-button').disabled, true);
  assert.equal(ui.calls.length, 2);
  wake({ body: hostedHealth }); await tick();
  assert.equal(ui.element('question').value, 'Keep this draft during the cold start.');
  assert.equal(ui.element('run-button').disabled, false);
  assert.equal(ui.element('demo-button').disabled, false);
  assert.equal(ui.element('retry-connection-button').disabled, false);
  assert.deepEqual(ui.calls.map(({ path, method }) => [path, method]), [['/api/health', 'GET'], ['/api/health', 'GET']]);
  assert.deepEqual(ui.failures, []);
});

for (const status of [429, 503]) {
  test(`hosted HTTP ${status} preserves the backend detail and health retry never reposts the job`, async (t) => {
    const detail = status === 429 ? 'Daily session quota reached. Please try a public replay.' : 'Free live capacity is currently unavailable. Please try later.';
    const ui = harness({ query: '', health: hostedHealth, postStatus: status, post: () => ({ detail }) });
    t.after(() => ui.dispose()); await tick();
    ui.element('question').value = 'Find public rainfall observations for Delhi.';
    ui.dispatch('audit-form', 'submit'); await tick();
    assert.equal(ui.element('run-error').textContent, detail);
    assert.equal(ui.element('run-status').textContent, 'Failed');
    assert.equal(ui.element('new-audit-button').disabled, false);
    ui.dispatch('retry-connection-button', 'click'); await tick();
    assert.equal(ui.calls.filter((call) => call.method === 'POST').length, 1);
    assert.equal(ui.calls.filter((call) => call.path === '/api/health').length, 2);
    assert.equal(ui.element('run-error').textContent, detail);
    assert.equal(ui.element('question').value, 'Find public rainfall observations for Delhi.');
    assert.equal(ui.element('report-download').hidden, true);
    assert.deepEqual(ui.failures, []);
  });
}

test('hosted evidence replays remain publicly identified instead of being labeled private session runs', async (t) => {
  for (const id of [savedId, '293199812b1c45b282d2a6c13091437e']) {
    const ui = harness({ health: hostedHealth, query: `?run=${id}`, apiRuns: { [id]: run({ id }) } });
    t.after(() => ui.dispose()); await tick();
    assert.equal(ui.element('run-access-note').hidden, false);
    assert.match(ui.element('run-access-note').textContent, /Public captured evidence.*available to other browsers/);
    assert.ok(ui.calls.every((call) => call.method === 'GET'));
    ui.dispatch('new-audit-button', 'click');
    assert.equal(ui.element('run-access-note').hidden, true);
    assert.equal(ui.element('run-access-note').textContent, '');
    assert.deepEqual(ui.failures, []);
  }
});

test('an unconfigured hosted server does not invite live submission or require a visitor API key', async (t) => {
  const ui = harness({ query: '', health: { ...hostedHealth, ready: false, model_configured: false } });
  t.after(() => ui.dispose()); await tick();
  assert.equal(ui.element('run-button').disabled, true);
  assert.equal(ui.element('demo-button').disabled, false);
  assert.match(ui.element('availability-message').textContent, /Hosted live audits need setup/);
  assert.match(ui.element('configuration-note').textContent, /No account or API key is needed here/);
  assert.doesNotMatch(ui.element('configuration-note').textContent, /on this computer|local Codex CLI/);
  assert.deepEqual(ui.calls.map(({ path, method }) => [path, method]), [['/api/health', 'GET']]);
});

test('temporary HTML 502 and JSON 503 status failures recover with GETs and cannot duplicate the submitted audit', async (t) => {
  const id = 'e'.repeat(32); let releaseSecond;
  const question = 'Compare public daily temperatures without losing my draft.';
  const ui = harness({ query: '', health: hostedHealth, fastPoll: true,
    post: (brief) => run({ id, status: 'running', question: brief.question, candidates: [] }),
    runSequences: { [id]: [{ status: 502, unreadable: true }, () => new Promise((resolve) => { releaseSecond = resolve; }), { body: run({ id, question }) }] } });
  t.after(() => ui.dispose()); await tick();
  ui.element('question').value = question; ui.dispatch('audit-form', 'submit');
  await waitFor(() => typeof releaseSecond === 'function', 'The second read should follow the transient HTML response.');
  assert.equal(ui.element('run-button').disabled, true);
  assert.equal(ui.element('new-audit-button').disabled, true);
  ui.dispatch('audit-form', 'submit'); ui.dispatch('new-audit-button', 'click');
  assert.equal(ui.element('question').value, question, 'A reset during active recovery must not discard the known run.');
  releaseSecond({ status: 503, body: { detail: 'The host is briefly unavailable.' } });
  await waitFor(() => ui.element('run-status').textContent === 'Complete', 'The existing run should be rendered after recovery.');
  assert.equal(ui.calls.filter((call) => call.method === 'POST').length, 1);
  assert.equal(ui.calls.filter((call) => call.path === `/api/runs/${id}`).length, 3);
  assert.equal(ui.element('question').value, question);
  assert.equal(ui.element('run-error').hidden, true);
  assert.equal(ui.element('report-download').href, `/api/runs/${id}/report`);
  assert.deepEqual(ui.failures, []);
});

test('exhausted status retries preserve the draft and explicit connection retry reads the same run without a POST', async (t) => {
  const id = 'd'.repeat(32); let wake;
  const ui = harness({ query: '', fastPoll: true,
    healthSequence: [{ body: hostedHealth }, () => new Promise((resolve) => { wake = resolve; })],
    post: () => run({ id, status: 'running', candidates: [] }),
    runSequences: { [id]: [503, 503, 503].map((status) => ({ status, body: { detail: 'Host unavailable.' } })).concat({ body: run({ id }) }) } });
  t.after(() => ui.dispose()); await tick();
  ui.element('question').value = 'Keep this draft while the host recovers.'; ui.dispatch('audit-form', 'submit');
  await waitFor(() => ui.element('run-status').textContent === 'Status unavailable', 'Reads must stop after the bounded retry attempts.');
  assert.equal(ui.calls.filter((call) => call.path === `/api/runs/${id}`).length, 3);
  assert.equal(ui.element('run-button').disabled, true);
  assert.equal(ui.element('demo-button').disabled, true);
  assert.equal(ui.element('new-audit-button').disabled, false, 'An explicit reset remains available after polling pauses.');
  ui.dispatch('audit-form', 'submit'); ui.dispatch('demo-button', 'click');
  assert.equal(ui.calls.filter((call) => call.method === 'POST').length, 1);
  ui.dispatch('retry-connection-button', 'click'); ui.dispatch('retry-connection-button', 'click');
  assert.equal(ui.calls.filter((call) => call.path === '/api/health').length, 2);
  wake({ body: hostedHealth });
  await waitFor(() => ui.element('run-status').textContent === 'Complete', 'Manual recovery should read the existing run.');
  assert.equal(ui.calls.filter((call) => call.path === `/api/runs/${id}`).length, 4);
  assert.equal(ui.calls.filter((call) => call.method === 'POST').length, 1);
  assert.equal(ui.element('question').value, 'Keep this draft while the host recovers.');
  assert.deepEqual(ui.failures, []);
});

test('reset during an in-flight connection recovery cannot reattach the old paused run', async (t) => {
  const oldId = 'c'.repeat(32); const newId = 'b'.repeat(32); let wake; let posts = 0;
  const ui = harness({ query: '', fastPoll: true,
    healthSequence: [{ body: hostedHealth }, () => new Promise((resolve) => { wake = resolve; })],
    post: (brief) => ++posts === 1 ? run({ id: oldId, status: 'running', candidates: [] }) : run({ id: newId, question: brief.question }),
    runSequences: { [oldId]: [{ status: 503, body: { detail: 'Unavailable.' } }] } });
  t.after(() => ui.dispose()); await tick();
  ui.element('question').value = 'An original public-data question.'; ui.dispatch('audit-form', 'submit');
  await waitFor(() => ui.element('run-status').textContent === 'Status unavailable', 'The original run should pause.');
  ui.dispatch('retry-connection-button', 'click');
  assert.equal(typeof wake, 'function');
  ui.dispatch('new-audit-button', 'click');
  ui.element('question').value = 'A deliberately different public-data question.'; ui.dispatch('audit-form', 'submit'); await tick();
  wake({ body: hostedHealth }); await new Promise((resolve) => setTimeout(resolve, 20));
  assert.equal(ui.calls.filter((call) => call.path === `/api/runs/${oldId}`).length, 3);
  assert.equal(ui.calls.filter((call) => call.method === 'POST').length, 2, 'Only the two explicit submissions may create audits.');
  assert.equal(ui.location.searchParams.get('run'), newId);
  assert.equal(ui.element('run-question').textContent, 'A deliberately different public-data question.');
  assert.equal(ui.element('report-download').href, `/api/runs/${newId}/report`);
  assert.deepEqual(ui.failures, []);
});

test('automatic status tracking has a deadline and manual recovery does not renew that budget', async (t) => {
  const id = 'a'.repeat(32); let now = 1000; let releaseFirst;
  const running = run({ id, status: 'running', candidates: [] });
  const ui = harness({ query: '', health: hostedHealth, fastPoll: true, clock: () => now,
    post: () => running, runSequences: { [id]: [() => new Promise((resolve) => { releaseFirst = resolve; }), { body: running }] } });
  t.after(() => ui.dispose()); await tick();
  ui.element('question').value = 'A public audit with bounded status tracking.'; ui.dispatch('audit-form', 'submit');
  await waitFor(() => typeof releaseFirst === 'function', 'The first status request should start.');
  now += 5 * 60 * 1000 + 1; releaseFirst({ body: running });
  await waitFor(() => /time limit/.test(ui.element('run-error').textContent), 'A running response must not extend the tracking deadline.');
  assert.equal(ui.calls.filter((call) => call.path === `/api/runs/${id}`).length, 1);
  ui.dispatch('retry-connection-button', 'click');
  await waitFor(() => ui.calls.filter((call) => call.path === `/api/runs/${id}`).length === 2, 'Manual recovery may read once after the deadline.');
  await new Promise((resolve) => setTimeout(resolve, 20));
  assert.equal(ui.calls.filter((call) => call.path === `/api/runs/${id}`).length, 2);
  assert.equal(ui.calls.filter((call) => call.method === 'POST').length, 1);
  assert.match(ui.element('run-error').textContent, /time limit/);
  assert.equal(ui.element('question').value, 'A public audit with bounded status tracking.');
  assert.deepEqual(ui.failures, []);
});

for (const status of [404, 429]) {
  test(`HTTP ${status} status responses are not automatically retried`, async (t) => {
    const id = '9'.repeat(32);
    const ui = harness({ query: '', health: hostedHealth, fastPoll: true,
      post: () => run({ id, status: 'running', candidates: [] }),
      runSequences: { [id]: [{ status, body: { detail: 'This status request cannot continue.' } }] } });
    t.after(() => ui.dispose()); await tick();
    ui.element('question').value = 'Read public observation data.'; ui.dispatch('audit-form', 'submit');
    await waitFor(() => ui.element('run-status').textContent === 'Status unavailable', 'The failed status read should be shown.');
    ui.dispatch('retry-connection-button', 'click'); await new Promise((resolve) => setTimeout(resolve, 20));
    assert.equal(ui.calls.filter((call) => call.path === `/api/runs/${id}`).length, 1);
    assert.equal(ui.calls.filter((call) => call.method === 'POST').length, 1);
    assert.match(ui.element('run-error').textContent, /This status request cannot continue/);
    assert.deepEqual(ui.failures, []);
  });
}

test('an HTML 502 on audit submission is reported as unconfirmed and is never automatically resubmitted', async (t) => {
  const ui = harness({ query: '', health: hostedHealth, fastPoll: true, postStatus: 502, postUnreadable: true, post: () => ({}) });
  t.after(() => ui.dispose()); await tick();
  ui.element('question').value = 'Keep this public question after a proxy error.'; ui.dispatch('audit-form', 'submit'); await tick();
  assert.match(ui.element('run-error').textContent, /HTTP 502/);
  assert.match(ui.element('run-summary').textContent, /did not confirm whether the audit started.*No automatic resubmission/);
  ui.dispatch('retry-connection-button', 'click'); await new Promise((resolve) => setTimeout(resolve, 20));
  assert.equal(ui.calls.filter((call) => call.method === 'POST').length, 1);
  assert.equal(ui.calls.filter((call) => /^\/api\/runs\//.test(call.path)).length, 0);
  assert.equal(ui.element('question').value, 'Keep this public question after a proxy error.');
  assert.deepEqual(ui.failures, []);
});

test('a transient initial saved-run read recovers the same ID and restores its brief once', async (t) => {
  let releaseRunning; let releaseComplete;
  const saved = run({ status: 'running', candidates: [] });
  const ui = harness({ health: hostedHealth, fastPoll: true, runSequences: { [savedId]: [
    { status: 502, unreadable: true },
    () => new Promise((resolve) => { releaseRunning = resolve; }),
    () => new Promise((resolve) => { releaseComplete = resolve; })
  ] } });
  t.after(() => ui.dispose());
  await waitFor(() => typeof releaseRunning === 'function', 'The saved run should retry its transient initial read.');
  releaseRunning({ body: saved });
  await waitFor(() => typeof releaseComplete === 'function', 'The existing active run should continue polling.');
  assert.equal(ui.element('question').value, saved.request.question);
  assert.equal(ui.element('time-grain').value, 'day');
  ui.element('question').value = 'An edited draft while the existing result finishes.';
  releaseComplete({ body: run() });
  await waitFor(() => ui.element('run-status').textContent === 'Complete', 'The captured result should finish.');
  assert.equal(ui.element('question').value, 'An edited draft while the existing result finishes.', 'Later status responses must not overwrite a draft.');
  assert.equal(ui.calls.filter((call) => call.method === 'POST').length, 0);
  assert.equal(ui.calls.filter((call) => call.path === `/api/runs/${savedId}`).length, 3);
  assert.deepEqual(ui.failures, []);
});

test('editing a draft during initial saved-run recovery prevents restoration from clobbering it', async (t) => {
  let release;
  const ui = harness({ health: hostedHealth, fastPoll: true, runSequences: { [savedId]: [
    { status: 503, body: { detail: 'The host is waking.' } }, () => new Promise((resolve) => { release = resolve; })
  ] } });
  t.after(() => ui.dispose());
  await waitFor(() => typeof release === 'function', 'Initial read recovery should begin.');
  ui.element('question').value = 'Keep my in-progress new draft.'; ui.element('region').value = 'My chosen region';
  release({ body: run() });
  await waitFor(() => ui.element('run-status').textContent === 'Complete', 'The old result should render separately from the draft.');
  assert.equal(ui.element('question').value, 'Keep my in-progress new draft.');
  assert.equal(ui.element('region').value, 'My chosen region');
  assert.equal(ui.element('columns').value, '');
  assert.equal(ui.calls.filter((call) => call.method === 'POST').length, 0);
  assert.deepEqual(ui.failures, []);
});
