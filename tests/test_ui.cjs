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
const hostile = '<img src=x onerror="alert(1)"><script>alert(2)</script> javascript:alert(3)';
const tick = () => new Promise((resolve) => setImmediate(resolve));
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

function harness({ savedRun = run(), query = `?run=${savedId}`, post } = {}) {
  const elements = new Map();
  const timers = new Set();
  const calls = [];
  const failures = [];
  const windowListeners = new Map();

  class Element {
    constructor(tag) {
      this.tagName = tag.toUpperCase(); this.children = []; this._text = ''; this.className = '';
      this.hidden = false; this.value = ''; this.attributes = {}; this.listeners = new Map();
    }
    get textContent() { return this._text + this.children.map((child) => child.textContent).join(''); }
    set textContent(value) { this._text = String(value); this.children = []; }
    set innerHTML(_) { throw new Error('Unsafe HTML rendering reached the test DOM.'); }
    insertAdjacentHTML() { throw new Error('Unsafe HTML rendering reached the test DOM.'); }
    append(...children) { this.children.push(...children); }
    replaceChildren(...children) { this._text = ''; this.children = children; }
    replaceWith(replacement) { elements.set(this.id, replacement); }
    setAttribute(name, value) { this.attributes[name] = String(value); }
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
  }

  for (const match of html.matchAll(/<([a-z][a-z0-9]*)\b([^>]*\bid="([^"]+)"[^>]*)>/gi)) {
    const element = new Element(match[1]); element.id = match[3];
    element.hidden = /\bhidden(?:\s|=|$)/.test(match[2]);
    elements.set(element.id, element);
  }
  elements.get('time-grain').value = 'unspecified';
  elements.get('run-button').append(new Element('span'));
  const document = {
    getElementById(id) {
      assert.ok(elements.has(id), `The script referenced a missing HTML id: ${id}`);
      return elements.get(id);
    },
    createElement(tag) { return new Element(tag); },
    createTextNode(text) { const element = new Element('#text'); element.textContent = text; return element; }
  };
  const location = new URL(`http://127.0.0.1:8765/${query}#results`);
  const window = {
    location,
    matchMedia() { return { matches: true }; },
    history: { replaceState(_state, _unused, url) { window.location = new URL(url); } },
    addEventListener(name, listener) { windowListeners.set(name, listener); }
  };
  const response = (body, status = 200) => ({ ok: status < 400, status, async json() { return body; } });
  const context = vm.createContext({
    document, window, URL, URLSearchParams, AbortController, console,
    setTimeout(callback, delay) {
      const timer = setTimeout(() => { timers.delete(timer); callback(); }, delay);
      timer.unref(); timers.add(timer); return timer;
    },
    clearTimeout(timer) { clearTimeout(timer); timers.delete(timer); },
    async fetch(url, options = {}) {
      const call = { path: String(url), method: options.method || 'GET', body: options.body ? JSON.parse(options.body) : null };
      calls.push(call);
      if (call.path === '/api/health' && call.method === 'GET') return response({ ready: true, produck_configured: true, model_configured: true, model_backend: 'api' });
      if (call.path === `/api/runs/${savedId}` && call.method === 'GET') return response(savedRun);
      if (call.path === '/api/runs' && call.method === 'POST' && post) return response(await post(call.body));
      failures.push(call);
      return response({ detail: 'Unexpected test request.' }, 500);
    }
  });
  vm.runInContext(appSource, context, { filename: 'static/app.js' });
  return {
    calls, failures, element: (id) => document.getElementById(id),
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
