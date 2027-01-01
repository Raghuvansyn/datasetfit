'use strict';

const $ = (id) => document.getElementById(id);
const publicDemoMode = document.querySelector('meta[name="datasetfit-mode"]')?.content === 'public-demo';
const PUBLIC_SAMPLE_ID = '00000000000000000000000000000001';
const PUBLIC_RUNS = Object.freeze({
  a323adc79cc949be8bf87c51a3b569a8: 'live',
  '449a9b1b38024e25ab15b0aac87e6de6': 'live',
  cd11d3da3d4444a2a9478a4ae0505288: 'live',
  [PUBLIC_SAMPLE_ID]: 'demo'
});
// Hosted public evidence also includes Iris; the static export stays narrower.
const PUBLIC_EVIDENCE_IDS = Object.freeze([...Object.keys(PUBLIC_RUNS), '293199812b1c45b282d2a6c13091437e']);
const statusLabels = { pass: 'Passed', reject: 'Mismatch', partial: 'Partial results', unknown: 'Unverified', pending: 'Queued', running: 'In progress', completed: 'Complete', failed: 'Failed' };
const candidateLabels = { pass: 'Sample checks passed', reject: 'Sample mismatch', partial: 'Needs review', unknown: 'Unverified' };
let busy = false;
let health = null;
let activeRunId = null;
let pollTimer = null;
let generation = 0;
let viewingSavedRun = false;
let healthCheckInFlight = false;
let displayedRunId = null;
let statusCheckPaused = false;
let statusDeadline = 0;
let pendingBriefRestore = null;
const STATUS_RETRY_DELAYS = [1200, 2500];
// The backend's four-minute work budget is unchanged; allow time to read its result.
const STATUS_TRACKING_MS = 5 * 60 * 1000;

function element(tag, className, text) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text !== undefined && text !== null) el.textContent = String(text);
  return el;
}
function safeUrl(value) {
  try { const url = new URL(value); return ['https:', 'http:'].includes(url.protocol) ? url.href : null; } catch { return null; }
}
function addExternalLink(parent, label, value, className = '') {
  const href = safeUrl(value);
  if (!href) return;
  const link = element('a', className, label || new URL(href).hostname);
  link.href = href; link.target = '_blank'; link.rel = 'noopener noreferrer';
  parent.append(link);
}
function asText(value) {
  if (value === null || value === undefined) return '—';
  if (typeof value === 'object') return JSON.stringify(value);
  return String(value);
}
function list(value) { return Array.isArray(value) ? value : []; }
function formatNumber(value) { return typeof value === 'number' && Number.isFinite(value) ? value.toLocaleString() : '—'; }
function badge(status, labels = statusLabels) {
  const safeStatus = Object.hasOwn(statusLabels, status) ? status : 'unknown';
  return element('span', `badge ${safeStatus}`, labels[safeStatus] || safeStatus);
}
function setBusy(value) {
  busy = value;
  $('run-button').disabled = value || statusCheckPaused || publicDemoMode || health?.ready !== true;
  $('demo-button').disabled = value || statusCheckPaused || health?.server_unavailable === true;
  $('new-audit-button').disabled = value;
  $('run-button').querySelector('span').textContent = value ? (publicDemoMode ? 'Opening saved audit' : 'Audit in progress') : statusCheckPaused ? 'Status check paused' : publicDemoMode ? 'Live audit unavailable' : 'Run live audit';
  $('audit-form').setAttribute('aria-busy', String(value));
}
async function request(path, options = {}) {
  if (publicDemoMode) return publicRequest(path, options);
  return fetchJson(path, options);
}
async function publicRequest(path, options = {}) {
  const method = options.method === undefined ? 'GET' : typeof options.method === 'string' ? options.method.toUpperCase() : '';
  if (method !== 'GET' || options.body !== undefined) throw new Error('This public demo cannot run new audits. Choose a captured audit or the fixed sample demo.');
  if (path === '/api/health') return { ready: false, public_demo: true, demo_available: true, status: 'public_demo' };
  const match = typeof path === 'string' && path.match(/^\/api\/runs\/([a-f0-9]{32})$/);
  if (!match || !Object.hasOwn(PUBLIC_RUNS, match[1])) throw new Error('That audit is not included in this public demo. Choose a captured audit from the Evidence lab.');
  const id = match[1];
  const run = await fetchJson(`/public-data/runs/${id}.json`, { method: 'GET', credentials: 'omit' });
  if (!run || run.id !== id || run.mode !== PUBLIC_RUNS[id] || !['completed', 'partial', 'failed'].includes(run.status)) throw new Error('This captured audit file could not be validated. No new audit has been started.');
  return run;
}
function downloadPath(id, kind) {
  if (!publicDemoMode) return `/api/runs/${encodeURIComponent(id)}/${kind}`;
  if (!Object.hasOwn(PUBLIC_RUNS, id) || !['report', 'loader'].includes(kind)) return null;
  return `/public-data/runs/${id}.${kind === 'report' ? 'md' : 'py'}`;
}
async function fetchJson(path, options = {}) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 25000);
  try {
    const response = await fetch(path, { credentials: 'same-origin', ...options, signal: controller.signal });
    let data;
    try { data = await response.json(); } catch {
      throw Object.assign(new Error(`The server returned an unreadable response (HTTP ${response.status}). Please try again.`), { status: response.status });
    }
    if (!response.ok) {
      const detail = typeof data.detail === 'string' ? data.detail : typeof data.error === 'string' ? data.error : `Request failed (${response.status}).`;
      throw Object.assign(new Error(detail), { status: response.status });
    }
    return data;
  } catch (error) {
    if (error.name === 'AbortError') throw Object.assign(new Error('The server took too long to respond. Your run may still be processing; try checking again.'), { transient: true });
    if (error instanceof TypeError) throw Object.assign(new Error('Could not reach the server. Check your connection and try again.'), { transient: true });
    throw error;
  } finally { clearTimeout(timeout); }
}
async function checkHealth() {
  if (healthCheckInFlight) return;
  const healthGeneration = generation;
  healthCheckInFlight = true;
  $('retry-connection-button').disabled = true;
  $('retry-connection-button').textContent = 'Checking connection…';
  try {
    health = await request('/api/health');
    $('public-demo-banner').hidden = !publicDemoMode;
    $('connection-text').textContent = publicDemoMode ? 'Public replay demo' : health.ready ? (health.hosted ? 'Hosted live mode configured' : 'Live mode configured') : 'Sample demo available';
    $('connection').className = `connection ${health.ready ? 'ready' : ''}`;
    $('availability-message').textContent = publicDemoMode ? 'Public demo: view captured audits or the fixed sample. New questions cannot run here.' : health.ready ? 'Live audits are configured on this computer.' : 'Live audits need setup. You can still try the sample demo.';
    $('retry-connection-button').hidden = publicDemoMode || health.hosted !== true;
    $('hosted-session-note').hidden = publicDemoMode || health.hosted !== true;
    if (publicDemoMode) {
      $('configuration-note').textContent = 'This public site serves saved audit evidence and a precomputed synthetic sample. No live backend, model, or Produck credentials are connected. Editing a question does not execute it; the live application requires a separately configured backend.';
    } else if (health.hosted === true) {
      $('availability-message').textContent = health.ready ? 'Judges can ask their own public-data question. Audits take up to 4 minutes; free capacity is limited.' : 'Hosted live audits need setup. You can still review public evidence or try the sample demo.';
      const limits = health.limits || {};
      const count = (value) => Number.isInteger(value) && value > 0 ? String(value) : 'not reported';
      const capacity = `Limits: ${count(limits.session_per_day)}/session/day, ${count(limits.ip_per_day)}/IP/day, ${count(limits.global_per_day)} total/day; ${count(limits.max_active)} active run(s).`;
      const retention = Number.isFinite(health.retention_hours) && health.retention_hours > 0 ? `Runs last at most ${health.retention_hours} hours.` : 'Run retention is limited.';
      const persistence = health.state_persistence === 'ephemeral' ? ' Runs and daily counters reset when the free instance restarts.' : '';
      $('configuration-note').textContent = `Questions go to the model, Produck, and downstream providers. Use public information only; avoid sensitive details. Data sent to the free Gemini service may be used to improve Google products. No account or API key is needed here. ${capacity} ${retention}${persistence} Configuration does not verify authentication; that is tested when an audit runs.`;
    } else if (!health.ready) {
      const modelMissing = health.model_backend === 'codex' ? 'the local Codex CLI with an existing login' : 'model API credentials and a model name (or the local Codex backend)';
      const missing = [!health.produck_configured && 'a Produck API key', !health.model_configured && modelMissing].filter(Boolean);
      $('configuration-note').textContent = `Live audits need ${missing.length ? missing.join(' and ') : 'valid service configuration'} configured on the server. The sample demo works without them.`;
    } else if (health.model_backend === 'codex') {
      $('configuration-note').textContent = 'Live planning uses the local Codex CLI and the ChatGPT login configured on the computer running DatasetFit. A separate model API key is not required for this backend. Authentication is checked when an audit runs.';
    } else {
      $('configuration-note').textContent = 'Live planning uses the model API configured on the DatasetFit server. Produck provides tool discovery and execution. Credentials stay on the server; authentication is checked when an audit runs.';
    }
    updateRunAccessNote();
    if (statusCheckPaused && activeRunId && generation === healthGeneration && !publicDemoMode) {
      statusCheckPaused = false;
      setBusy(true);
      // Explicit recovery reads this run once even after the automatic-check deadline.
      schedulePoll(generation, 0, 0, true);
    } else if (!busy) setBusy(false);
  } catch {
    $('connection-text').textContent = 'Server unavailable';
    $('connection').className = 'connection unavailable';
    health = { ...health, ready: false, server_unavailable: true };
    $('availability-message').textContent = 'Server unavailable or still waking up. Wait a moment, then retry the connection.';
    $('configuration-note').textContent = 'The server did not respond successfully. A free hosted instance may need time to wake up; a local server may need to be started. Retry connection checks availability and can resume reading the current run. It never restarts or resubmits an audit.';
    $('retry-connection-button').hidden = publicDemoMode;
    updateRunAccessNote();
    if (!busy) setBusy(false);
  } finally {
    healthCheckInFlight = false;
    $('retry-connection-button').disabled = false;
    $('retry-connection-button').textContent = 'Retry connection';
  }
}
function updateRunAccessNote() {
  const hostedRun = !publicDemoMode && health?.hosted === true && typeof displayedRunId === 'string' && /^[a-f0-9]{32}$/.test(displayedRunId);
  $('run-access-note').hidden = !hostedRun;
  $('run-access-note').textContent = !hostedRun ? '' : PUBLIC_EVIDENCE_IDS.includes(displayedRunId)
    ? 'Public captured evidence: this replay remains available to other browsers and starts no new provider calls.'
    : 'This run belongs to this browser session. Its link will not open in another browser. Download the report before the retention limit or an instance restart removes it.';
}
function startNewAudit() {
  if (busy) return;
  ++generation;
  clearTimeout(pollTimer);
  pollTimer = null;
  activeRunId = null;
  statusCheckPaused = false;
  statusDeadline = 0;
  pendingBriefRestore = null;
  viewingSavedRun = false;
  for (const id of ['question', 'region', 'start-date', 'end-date', 'columns']) $(id).value = '';
  $('time-grain').value = 'unspecified';
  $('form-error').textContent = '';
  $('form-error').hidden = true;
  renderRun({ status: 'pending', candidates: [], events: [], usage: {} });
  $('results').hidden = true;
  $('run-question').textContent = '';
  $('run-summary').textContent = '';
  $('replay-note').textContent = '';
  $('pending-state').hidden = true;
  setBusy(false);
  const location = new URL(window.location.href);
  location.searchParams.delete('run');
  location.hash = 'workspace';
  window.history.replaceState(null, '', location);
  $('workspace').scrollIntoView({ behavior: 'auto', block: 'start' });
  $('question').focus({ preventScroll: true });
}
function readBrief(mode) {
  return {
    question: $('question').value.trim(), region: $('region').value.trim(),
    start_date: $('start-date').value || '', end_date: $('end-date').value || '',
    required_columns: $('columns').value.split(',').map((s) => s.trim()).filter(Boolean), time_grain: $('time-grain').value, mode
  };
}
async function startRun(mode) {
  if (busy || statusCheckPaused) return;
  $('form-error').hidden = true;
  if (publicDemoMode && mode !== 'demo') {
    $('form-error').textContent = 'New questions cannot be executed in this public demo. Choose a captured audit or Try sample demo for the fixed synthetic example.';
    $('form-error').hidden = false;
    return;
  }
  if (mode === 'demo') {
    $('question').value = 'Can I analyze daily temperatures in Delhi in January 2024 with population context?';
    $('region').value = 'Delhi'; $('start-date').value = '2024-01-01'; $('end-date').value = '2024-01-31';
    $('columns').value = 'date, city, temperature, population';
    $('time-grain').value = 'day';
  }
  if (!$('audit-form').reportValidity()) return;
  const brief = readBrief(mode);
  if (!brief.question) { $('form-error').textContent = 'Add a question so the agent knows what to check.'; $('form-error').hidden = false; return; }
  if (brief.question.length < 8) { $('form-error').textContent = 'Describe your research question in at least 8 characters.'; $('form-error').hidden = false; return; }
  if (brief.start_date && brief.end_date && brief.start_date > brief.end_date) { $('form-error').textContent = 'The end date must be on or after the start date.'; $('form-error').hidden = false; return; }
  if (brief.required_columns.length > 20 || brief.required_columns.some((column) => column.length > 120)) { $('form-error').textContent = 'Use up to 20 field names, each no longer than 120 characters.'; $('form-error').hidden = false; return; }
  clearTimeout(pollTimer); const thisGeneration = ++generation; activeRunId = null;
  statusCheckPaused = false;
  statusDeadline = Date.now() + STATUS_TRACKING_MS;
  pendingBriefRestore = null;
  viewingSavedRun = publicDemoMode;
  setBusy(true);
  renderRun({ status: 'pending', mode, question: brief.question, summary: publicDemoMode ? 'Opening the fixed synthetic example. No new inspection or API calls are being made.' : 'Preparing your audit…', candidates: [], events: [], usage: {} });
  $('results').scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' });
  try {
    const result = publicDemoMode ? await request(`/api/runs/${PUBLIC_SAMPLE_ID}`) : await request('/api/runs', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(brief) });
    if (generation !== thisGeneration) return;
    if (!result.id) throw new Error('The server did not return a run identifier.');
    activeRunId = result.id;
    if (/^[a-f0-9]{32}$/.test(result.id)) {
      const location = new URL(window.location.href);
      location.searchParams.set('run', result.id);
      window.history.replaceState(null, '', location);
    }
    if (result.status) renderRun(result);
    if (!['completed', 'partial', 'failed'].includes(result.status)) schedulePoll(thisGeneration);
    else setBusy(false);
  } catch (error) {
    if (generation !== thisGeneration) return;
    $('run-status').replaceWith(Object.assign(badge('failed'), { id: 'run-status' }));
    $('run-error').textContent = error.message; $('run-error').hidden = false; $('pending-state').hidden = true;
    $('run-summary').textContent = transientStatusError(error)
      ? 'The server did not confirm whether the audit started. No automatic resubmission was made.'
      : 'The audit could not start. No result is being presented as verified.';
    setBusy(false);
  }
}
async function loadRunFromLocation() {
  const ids = new URLSearchParams(window.location.search).getAll('run');
  if (!ids.length) return;
  if (ids.length !== 1 || !/^[a-f0-9]{32}$/.test(ids[0])) {
    $('form-error').textContent = 'This saved-run link is invalid. Use a link with one 32-character run ID, or start a new audit.';
    $('form-error').hidden = false;
    return;
  }
  clearTimeout(pollTimer);
  const thisGeneration = ++generation;
  activeRunId = ids[0];
  statusCheckPaused = false;
  statusDeadline = Date.now() + STATUS_TRACKING_MS;
  pendingBriefRestore = { id: activeRunId, values: Object.fromEntries(['question', 'region', 'start-date', 'end-date', 'columns', 'time-grain'].map((id) => [id, $(id).value])) };
  viewingSavedRun = true;
  setBusy(true);
  renderRun({ status: 'pending', question: 'Opening the saved audit…', summary: 'Loading this existing run. No new audit or model request is being started.', candidates: [], events: [], usage: {} });
  try {
    const run = await request(`/api/runs/${encodeURIComponent(activeRunId)}`);
    if (generation !== thisGeneration) return;
    if (run.id !== activeRunId) throw new Error('The server did not return the requested run.');
    renderRun(run);
    restoreLoadedBrief(run);
    if (window.location.hash === '#results') $('results').scrollIntoView({ behavior: 'auto', block: 'start' });
    if (['completed', 'partial', 'failed'].includes(run.status)) setBusy(false);
    else schedulePoll(thisGeneration);
  } catch (error) {
    if (generation !== thisGeneration) return;
    if (!publicDemoMode && transientStatusError(error)) {
      $('run-error').textContent = 'Connection interrupted while opening this run. Retrying its status without starting a new audit.';
      $('run-error').hidden = false;
      schedulePoll(thisGeneration, 1, STATUS_RETRY_DELAYS[0]);
      return;
    }
    activeRunId = null;
    pendingBriefRestore = null;
    renderRun({ status: 'failed', question: 'This saved audit could not be opened', summary: publicDemoMode ? 'Choose an included captured audit from the Evidence lab, or open the fixed sample demo.' : 'The current server could not return this run. Try a captured audit in the Evidence lab, or start a new audit from the workspace.', error: error.message, candidates: [], events: [], usage: {} });
    setBusy(false);
  }
}
function restoreBrief(run) {
  const saved = run.request && typeof run.request === 'object' && !Array.isArray(run.request) ? run.request : {};
  const question = typeof saved.question === 'string' ? saved.question : run.question;
  if (typeof question === 'string') $('question').value = question;
  for (const [field, id] of [['region', 'region'], ['start_date', 'start-date'], ['end_date', 'end-date']]) {
    if (typeof saved[field] === 'string') $(id).value = saved[field];
  }
  if (Array.isArray(saved.required_columns)) $('columns').value = saved.required_columns.filter((column) => typeof column === 'string').join(', ');
  if (['unspecified', 'day', 'month', 'year'].includes(saved.time_grain)) $('time-grain').value = saved.time_grain;
}
function restoreLoadedBrief(run) {
  const pending = pendingBriefRestore;
  if (!pending || pending.id !== run.id) return;
  pendingBriefRestore = null;
  if (Object.entries(pending.values).every(([id, value]) => $(id).value === value)) restoreBrief(run);
}
function transientStatusError(error) {
  return error.transient === true || [502, 503, 504].includes(error.status);
}
function pauseStatusCheck(message, recoverable = true) {
  statusCheckPaused = recoverable;
  $('run-error').textContent = `${message} ${recoverable ? 'The backend may still be working. Retry connection checks this same run without submitting another audit.' : 'No new audit has been submitted.'}`;
  $('run-error').hidden = false;
  $('pending-state').hidden = true;
  $('run-status').replaceWith(Object.assign(badge('unknown', { unknown: 'Status unavailable' }), { id: 'run-status' }));
  if (recoverable && !publicDemoMode) $('retry-connection-button').hidden = false;
  setBusy(false);
}
function schedulePoll(thisGeneration, failures = 0, delay = 1200, checkOnceAfterDeadline = false) {
  if (generation !== thisGeneration || !activeRunId) return;
  if (!checkOnceAfterDeadline && Date.now() >= statusDeadline) {
    pauseStatusCheck('Automatic status checks reached their time limit.');
    return;
  }
  pollTimer = setTimeout(async () => {
    pollTimer = null;
    if (generation !== thisGeneration || !activeRunId) return;
    if (!checkOnceAfterDeadline && Date.now() >= statusDeadline) {
      pauseStatusCheck('Automatic status checks reached their time limit.');
      return;
    }
    try {
      const run = await request(`/api/runs/${encodeURIComponent(activeRunId)}`);
      if (generation !== thisGeneration) return;
      if (run.id !== activeRunId) throw new Error('The server did not return the requested run.');
      statusCheckPaused = false;
      renderRun(run);
      restoreLoadedBrief(run);
      if (['completed', 'partial', 'failed'].includes(run.status)) setBusy(false);
      else schedulePoll(thisGeneration);
    } catch (error) {
      if (generation !== thisGeneration) return;
      if (transientStatusError(error) && failures < STATUS_RETRY_DELAYS.length && Date.now() < statusDeadline) {
        $('run-error').textContent = `Connection interrupted. Retrying this run's status check (${failures + 1}/${STATUS_RETRY_DELAYS.length}). No new audit is being submitted.`;
        $('run-error').hidden = false;
        schedulePoll(thisGeneration, failures + 1, STATUS_RETRY_DELAYS[failures]);
      } else pauseStatusCheck(`Status check interrupted: ${error.message}`, transientStatusError(error));
    }
  }, delay);
}
function renderRun(run, context = { replay: viewingSavedRun }) {
  displayedRunId = run.id || null;
  updateRunAccessNote();
  $('results').hidden = false;
  const terminal = ['completed', 'partial', 'failed'].includes(run.status);
  $('run-status').replaceWith(Object.assign(badge(run.status), { id: 'run-status' }));
  $('demo-banner').hidden = run.mode !== 'demo';
  const replay = Boolean(context.replay && run.id);
  $('replay-banner').hidden = !replay;
  $('replay-title').textContent = terminal ? 'Captured audit replay' : 'Existing audit · status view';
  $('replay-note').textContent = terminal ? 'Showing saved results, receipts, and usage. Opening this replay starts no new model or provider calls.' : 'Viewing an already-started audit. This page only fetches its status; the existing run may still be making model or provider calls.';
  const runKind = run.mode === 'demo' ? 'FIXTURE DEMO' : run.mode === 'live' ? 'LIVE AUDIT' : 'SAVED AUDIT';
  $('run-label').textContent = replay ? `${runKind} · ${terminal ? 'CAPTURED REPLAY' : 'EXISTING RUN'}` : run.mode === 'demo' ? 'FIXTURE DEMO · NO LIVE CALLS' : runKind;
  $('run-question').textContent = run.question || 'Dataset audit';
  $('run-summary').textContent = run.summary || (terminal ? 'Review the findings and evidence below.' : 'Discovering and checking candidate data sources…');
  $('run-error').hidden = !run.error;
  $('run-error').textContent = run.error ? asText(run.error) : '';
  const nextStepsNotice = typeof run.next_steps_notice === 'string' ? run.next_steps_notice.trim() : '';
  $('next-steps-notice').textContent = nextStepsNotice;
  $('next-steps-notice').hidden = !nextStepsNotice;
  renderAnalysisContract(run.analysis_contract);
  const candidates = list(run.candidates).slice(0, 3);
  $('pending-state').hidden = terminal || candidates.length > 0;
  $('empty-results').hidden = !terminal || candidates.length > 0 || run.status === 'failed';
  $('candidates').replaceChildren(...candidates.map(renderCandidate));
  const validRunId = typeof run.id === 'string' && /^[a-f0-9]{32}$/.test(run.id);
  for (const [id, suffix] of [['report-download', 'report'], ['loader-download', 'loader']]) {
    const hasOutput = suffix === 'report' || candidates.some((candidate) => candidate.fit !== 'reject' && list(candidate.sample_rows).length > 0);
    const href = validRunId ? downloadPath(run.id, suffix) : null;
    const enabled = Boolean(href && terminal && hasOutput && (suffix === 'report' || run.status !== 'failed'));
    $(id).hidden = !enabled;
    if (enabled) $(id).href = href;
    else $(id).removeAttribute('href');
  }
  renderEvents(list(run.events));
  renderUsage(run.usage || {});
}
function renderAnalysisContract(contract) {
  const data = contract && typeof contract === 'object' && !Array.isArray(contract) ? contract : {};
  const strings = (value) => list(value).filter((item) => typeof item === 'string' && item.trim());
  const fields = list(data.fields).filter((field) => field && typeof field === 'object' && (typeof field.concept === 'string' && field.concept.trim() || strings(field.columns).length)).slice(0, 20);
  const dates = strings(data.date_columns).slice(0, 12);
  const geography = strings(data.geography_columns).slice(0, 12);
  const notes = strings(data.notes).slice(0, 8);
  const grains = { day: 'Daily', month: 'Monthly', year: 'Yearly', unspecified: 'Not specified' };
  const hasGrain = ['day', 'month', 'year'].includes(data.time_grain);
  $('analysis-contract').hidden = !(fields.length || dates.length || geography.length || notes.length || hasGrain);
  const fixture = data.source === 'demo_fixture';
  $('contract-source').textContent = fixture ? 'Demo fixture' : data.source === 'model_inferred' ? 'Model inferred' : 'Interpretation';
  $('contract-review').textContent = fixture ? 'Demo fixture interpretation — review these requirements' : 'AI interpretation — review these requirements';
  $('contract-fields').replaceChildren(...fields.map((field) => {
    const item = element('li');
    const heading = element('div', 'contract-field-heading');
    heading.append(element('strong', '', typeof field.concept === 'string' && field.concept.trim() ? field.concept : 'Unnamed concept'), element('span', 'contract-kind', ['number', 'text', 'date', 'any'].includes(field.kind) ? field.kind : 'any'));
    item.append(heading);
    const aliases = strings(field.columns).slice(0, 12);
    const aliasLine = element('p', 'contract-aliases');
    aliasLine.append(element('span', '', 'Column aliases: '), element('code', '', aliases.length ? aliases.join(', ') : 'Not specified'));
    item.append(aliasLine);
    return item;
  }));
  const context = [['Time resolution', grains[data.time_grain] || 'Not specified'], ['Date column aliases', dates.join(', ') || 'Not specified'], ['Geography column aliases', geography.join(', ') || 'Not specified']];
  $('contract-context').replaceChildren(...context.map(([label, value]) => { const group = element('div'); group.append(element('dt', '', label), element('dd', '', value)); return group; }));
  $('contract-notes').replaceChildren(...notes.map((note) => element('li', '', note)));
}
function renderCandidate(candidate, index) {
  const fit = ['pass', 'partial', 'reject', 'unknown'].includes(candidate.fit) ? candidate.fit : 'unknown';
  const card = element('article', `candidate-card fit-${fit}`);
  const body = element('div', 'candidate-body');
  const top = element('div', 'candidate-top'); top.append(element('span', 'candidate-index', `CANDIDATE 0${index + 1}`), badge(fit, candidateLabels)); body.append(top);
  body.append(element('h3', '', candidate.name || 'Unnamed dataset'));
  const source = candidate.source_url || candidate.url;
  if (safeUrl(source)) addExternalLink(body, `${new URL(source).hostname.replace(/^www\./, '')} ↗`, source, 'source-link');
  body.append(element('p', 'candidate-reason', candidate.reason || 'Insufficient evidence to determine suitability.'));
  const checks = element('ul', 'check-list');
  for (const check of list(candidate.checks)) {
    const status = ['pass', 'partial', 'reject', 'unknown'].includes(check.status) ? check.status : 'unknown';
    const item = element('li'); const symbol = { pass: '✓', reject: '×', partial: '!', unknown: '?' }[status];
    const mark = element('span', `check-mark ${status}`, symbol); mark.setAttribute('aria-label', status);
    const text = element('div'); text.append(element('strong', '', check.name || 'Check'));
    if (check.detail) text.append(element('small', '', asText(check.detail)));
    item.append(mark, text); checks.append(item);
  }
  if (!checks.children.length) checks.append(element('li', 'subtle', 'No sample checks reported.'));
  body.append(checks);
  const nextSteps = renderNextSteps(candidate.next_steps, index);
  if (nextSteps) body.append(nextSteps);
  const meta = element('div', 'candidate-meta'); const license = element('div'); license.append(element('b', '', 'Published license: '), document.createTextNode(asText(candidate.license || 'Not verified'))); meta.append(license);
  for (const limitation of list(candidate.limitations)) meta.append(element('p', 'limitation', asText(limitation)));
  const evidence = element('div', 'evidence-links');
  for (const item of list(candidate.evidence)) addExternalLink(evidence, `${item.label || 'Source'} ↗`, item.url);
  if (evidence.children.length) meta.append(evidence);
  body.append(meta); card.append(body);
  const details = element('details', 'sample-details');
  const rows = list(candidate.sample_rows).slice(0, 5);
  details.append(element('summary', '', `Inspect sample · ${rows.length} displayed row${rows.length === 1 ? '' : 's'}`));
  if (rows.length) {
    const columns = list(candidate.columns).length ? candidate.columns : Object.keys(rows[0] || {});
    const selectedColumns = columns.slice(0, 60); const wrapper = element('div', 'sample-table-wrap'); const table = element('table', 'sample-table');
    table.setAttribute('aria-label', `${candidate.name || 'Dataset'} sample`);
    const head = element('thead'); const headerRow = element('tr');
    for (const column of selectedColumns) { const th = element('th', '', column); th.scope = 'col'; headerRow.append(th); }
    head.append(headerRow); table.append(head); const tbody = element('tbody');
    for (const row of rows) { const tr = element('tr'); for (const column of selectedColumns) tr.append(element('td', '', asText(row?.[column]))); tbody.append(tr); }
    table.append(tbody); wrapper.append(table); details.append(wrapper);
    details.append(element('p', 'sample-note', 'Preview limited to 5 rows and 60 columns. Scroll horizontally to inspect all displayed fields. Sample findings do not prove full-dataset coverage.'));
  } else details.append(element('p', 'sample-note', 'No inspectable sample was returned. This is a limitation, not evidence that the dataset is empty.'));
  card.append(details); return card;
}
function renderNextSteps(value, candidateIndex) {
  const steps = list(value).filter((step) => step && typeof step === 'object' && !Array.isArray(step) && ['title', 'reason', 'action'].some((key) => typeof step[key] === 'string' && step[key].trim())).slice(0, 4);
  if (!steps.length) return null;
  const section = element('section', 'next-steps');
  const title = element('h4', '', 'What can I do instead?');
  title.id = `next-steps-title-${candidateIndex}`;
  section.setAttribute('aria-labelledby', title.id);
  section.append(title, element('p', 'next-steps-intro', 'Reviewable options, not automatic fixes. Your brief stays unchanged.'));
  const options = element('ol', 'next-steps-list');
  for (const [index, step] of steps.entries()) {
    const item = element('li', 'next-step');
    const heading = element('div', 'next-step-heading');
    const number = element('span', 'next-step-number', String(index + 1).padStart(2, '0'));
    number.setAttribute('aria-hidden', 'true');
    heading.append(number, element('h5', '', typeof step.title === 'string' && step.title.trim() ? step.title : 'Review this option'));
    item.append(heading);
    item.append(element('span', `next-step-scope ${step.changes_question === true ? 'changes-question' : ''}`, step.changes_question === true ? 'Would change the question' : 'Inspect with the current question'));
    if (typeof step.reason === 'string' && step.reason.trim()) item.append(element('p', 'next-step-reason', step.reason));
    if (typeof step.action === 'string' && step.action.trim()) {
      const action = element('div', 'next-step-action');
      action.append(element('strong', '', 'Next action'), element('p', '', step.action));
      item.append(action);
    }
    const checks = list(step.evidence).filter((check) => check && typeof check === 'object' && !Array.isArray(check)).slice(0, 6);
    if (checks.length) {
      const details = element('details', 'next-step-evidence');
      details.append(element('summary', '', `Supporting checks · ${checks.length}`));
      const evidence = element('ul');
      for (const check of checks) {
        const evidenceItem = element('li');
        const labels = { pass: 'Passed', reject: 'Mismatch', partial: 'Partial', unknown: 'Unverified' };
        const status = Object.hasOwn(labels, check.status) ? check.status : 'unknown';
        const label = element('div', 'next-step-evidence-label');
        label.append(element('strong', '', typeof check.check === 'string' && check.check.trim() ? check.check : 'Recorded check'), element('span', `next-step-check-status ${status}`, labels[status]));
        evidenceItem.append(label);
        if (typeof check.detail === 'string' && check.detail.trim()) evidenceItem.append(element('p', '', check.detail));
        evidence.append(evidenceItem);
      }
      details.append(evidence);
      item.append(details);
    }
    options.append(item);
  }
  section.append(options);
  return section;
}
function renderEvents(events) {
  $('event-count').textContent = `${events.length} event${events.length === 1 ? '' : 's'}`;
  $('timeline-empty').hidden = events.length > 0;
  $('timeline').replaceChildren(...events.slice(-100).map((event) => {
    const item = element('li', ['failed', 'error', 'reject'].includes(event.status) ? 'event-error' : '');
    const text = element('div', 'timeline-message', event.message || event.stage || 'Activity recorded');
    const attributes = [event.stage, event.provider, event.tool].filter(Boolean);
    if (attributes.length) text.append(element('span', 'timeline-sub', attributes.join(' / ')));
    let time = ''; const parsed = new Date(event.timestamp);
    if (!Number.isNaN(parsed.getTime())) time = parsed.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    if (typeof event.duration_ms === 'number') time += `${time ? ' · ' : ''}${(event.duration_ms / 1000).toFixed(1)}s`;
    item.append(text, element('span', 'timeline-time', time)); return item;
  }));
}
function renderUsage(usage) {
  const reported = (value) => typeof value === 'number' && Number.isFinite(value) && value >= 0;
  const tokenMetric = (label, field) => reported(usage[field]) ? [label, usage[field]] : reported(usage[`known_${field}`]) ? [`Known ${label.toLowerCase()} (partial)`, usage[`known_${field}`]] : [label, null];
  const measurements = [tokenMetric('Input tokens', 'input_tokens'), tokenMetric('Output tokens', 'output_tokens'), tokenMetric('Total tokens', 'total_tokens'), [usage.model_call_count_scope === 'planner_invocations' ? 'Planner invocations' : 'Model calls', usage.model_calls], ['MCP calls', usage.mcp_calls], ['Sample fetches', usage.sample_fetches]];
  $('usage-metrics').replaceChildren(...measurements.map(([label, value]) => { const group = element('div'); group.append(element('dt', '', label), element('dd', '', formatNumber(value))); return group; }));
  const partial = usage.token_usage_complete === false || measurements.some(([label]) => label.startsWith('Known '));
  $('usage-note').textContent = `${usage.model_backend === 'codex' ? 'Planner: local Codex. ' : ''}${partial ? 'Partial provider reports: known token counts are reported subtotals, not complete run totals. ' : 'Tokens come from model responses when available. '}Produck credits and model costs are separate; an unmeasured value is shown as “—”.`;
  const providerIds = Array.isArray(usage.verified_provider_ids) ? usage.verified_provider_ids : usage.verified_providers;
  const providers = [...new Set(list(providerIds).filter((provider) => typeof provider === 'string' && provider.trim()))];
  const hasProviderEvidence = Array.isArray(providerIds) || typeof usage.multi_service_verified === 'boolean';
  $('provider-evidence').hidden = !hasProviderEvidence;
  $('provider-verification').textContent = usage.multi_service_verified === true ? 'Multiple services verified' : usage.multi_service_verified === false ? 'Multiple services not yet verified' : 'Multiple-service verification unknown';
  $('provider-verification').className = `provider-verification ${usage.multi_service_verified === true ? 'verified' : ''}`;
  $('verified-providers').replaceChildren(...providers.map((provider) => element('li', '', provider)));
  $('provider-evidence-note').textContent = providers.length ? 'Providers confirmed by matching receipts from application-controlled route calls in this run.' : 'No provider execution has been confirmed by controlled route receipts in this run.';
}
$('audit-form').addEventListener('submit', (event) => { event.preventDefault(); startRun('live'); });
$('demo-button').addEventListener('click', () => startRun('demo'));
$('new-audit-button').addEventListener('click', startNewAudit);
$('retry-connection-button').addEventListener('click', checkHealth);
window.addEventListener('pagehide', () => { generation++; clearTimeout(pollTimer); });
checkHealth();
loadRunFromLocation();
