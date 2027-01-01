# Hosting fresh DatasetFit audits for the hackathon

This guide deploys the Python app to **Render Free** and uses **Gemini's free API tier** for planning. Produck remains the route for service discovery and execution. Do not enable billing, purchase credits, or upgrade either service without the owner's approval.

## Verification status

The free public service is deployed at [datasetfit-live.onrender.com](https://datasetfit-live.onrender.com), running `d284fd36a4c57bbefef835b2d0756d72dc4b58b8`. Judges can submit a fresh public-data question without supplying credentials. On January 1, a [fresh audit of the original open-ended penguin question](evidence/reliability-patch-live-verification.json), with no download URL supplied, completed with seven model requests, seven MCP calls, and verified Exa/Firecrawl HTTP 200 receipts. It inspected 200 rows/eight columns; 199 values were finite in each requested measurement column, so sample fit remained **partial**. [Report](evidence/reliability-patch-live-report.md).

The [owner-session downloaded loader](evidence/reliability-patch-loader-verification.json) independently reproduced the bounded sample and missing-value markers; an independent client received 404 for the run/report/loader. This download used an HTTPS API client. The [current hosted smoke check](evidence/reliability-patch-hosted-smoke.json) passed without model/MCP calls, and the public JavaScript matched the released source. Both [CI jobs passed](https://github.com/Raghuvansyn/datasetfit/actions/runs/53106317752) with 181 backend and 34 frontend tests. The [December 31 browser acceptance](evidence/hosted-acceptance.json) remains separate historical evidence.

The first browser attempt failed at the model service before Produck ran; its [failure report](evidence/hosted-penguins-failed-attempt.md) is retained. A subsequent successful attempt does not guarantee provider availability. The existing API adapter supports one bounded model 5xx retry and safe numeric failure diagnostics; those controls were unchanged in this reliability patch. Earlier successful runs do not establish live retry behavior.

Earlier on January 1, the public service recovered from an HTTP 502 without a code or hosting change; its cause was not established. An open-ended audit then inspected zero rows after receiving a GitHub HTML preview, and a source-guided follow-up succeeded. The deployed same-file raw-download correction passed an actual download/loader regression using that exact preview. The later fresh acceptance selected an already-raw URL, so it did not exercise normalization. The [reliability patch record](RELIABILITY_PATCH.md) preserves both scopes and the original failures. No hosting plan, worker count, or audit budget changed.

The original [Sites demo](https://datasetfit-research-lab.snappybunch128.chatgpt.site) remains a static fixture and captured-audit viewer with a link to the live app. New questions run on Render. The free model project had billing disabled during setup; no paid upgrade was selected. Observed project limits for Flash-Lite were 15 requests/minute and 500/day; these are provider-controlled, not a capacity guarantee.

## 1. Create a free model project

Open [Google AI Studio's API keys page](https://aistudio.google.com/apikey) and sign in. First-time use can require acceptance of Google's terms; new users normally receive a default Cloud project and key after acceptance. Existing Cloud users may need to import a project. Some free projects require verification. Use a project whose **billing is disabled** and whose dashboard identifies the free tier; do not reuse a paid project without checking its billing state. [Official setup](https://aistudio.google.com/docs/api-key#google-cloud-projects)

The configured model is `gemini-3.5-flash-lite`, whose standard input and output are currently free on the free tier. Actual request-per-minute, token-per-minute, and daily allowances depend on the project. Check the active quota in AI Studio before inviting users; no particular free capacity is promised here. A quota error should pause the audit, not cause an automatic paid upgrade. [Model and pricing](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite), [quota dashboard and rules](https://aistudio.google.com/docs/rate-limits)

The adapter uses OpenAI-compatible Chat Completions, function tools, `max_completion_tokens=2400`, and optional `reasoning_effort=low`. The latter is set by this deployment. Both the ordinary response and the function-call/result continuation must work before considering the provider compatible. The audit allows at most one retry of a retryable model HTTP 5xx failure, after a one-second pause. Normal API planning uses at most seven requests and reserves the eighth for recovery, including failure of the final response. If a retry was used earlier, the final response may use the eighth request. The total never exceeds eight. Rate limits, authentication failures, network errors, and cancellation are not automatically retried. Failed-attempt token usage remains unknown. [Compatibility documentation](https://aistudio.google.com/docs/openai#function-calling)

**Public research data only.** Google's unpaid-service terms allow submitted content and generated responses to be used to improve products, and human reviewers may inspect them. The terms say not to submit sensitive, confidential, or personal information to unpaid services, with regional exceptions. Show this notice before accepting a question; do not treat free API use as private processing. [Data-use terms](https://aistudio.google.com/docs/terms#data-use-unpaid)

## 2. Deploy the repository to Render Free

Use the [DatasetFit repository](https://github.com/Raghuvansyn/datasetfit). In Render, create a Blueprint from its `render.yaml`, or create a Python Web Service using the equivalent settings below. Connect only the repository needed for this deployment. Select the **Free** instance, do not add payment details for this free-first setup, and do not select a paid disk or database. [Render's FastAPI guide](https://render.com/docs/deploy-fastapi)

| Setting | Repository configuration |
|---|---|
| Runtime | Python 3.13.11 |
| Plan | `free` |
| Build | `pip install -r requirements-lock.txt` |
| Start | `python scripts/start_hosted.py` |
| Health path | `/api/health` |
| Workers | Exactly one; enforced by the launcher |
| Bind | `0.0.0.0` on Render's `PORT` |

The launcher obtains its HTTPS public origin from `DATASETFIT_PUBLIC_ORIGIN` or Render's `RENDER_EXTERNAL_URL`. It fails startup if neither is an HTTPS URL. Keep the app and its browser frontend on the same origin. Do not copy the Mac's Codex login or authentication files to the host: hosted mode requires `MODEL_BACKEND=api`.

## 3. Set environment values privately

Enter both secret values in Render's environment configuration. The Blueprint marks them `sync: false`; it contains names, never values. Do not put keys into Git, browser JavaScript, screenshots, reports, or logs. Local development also supports `MODEL_API_KEY_FILE` and `PRODUCK_API_KEY_FILE`, but Render's environment fields are sufficient for this deployment.

| Variable | Value |
|---|---|
| `MODEL_API_KEY` | Private Gemini key from the free project |
| `PRODUCK_API_KEY` | Private Produck router key |
| `MODEL_BACKEND` | `api` |
| `MODEL_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai` |
| `MODEL_NAME` | `gemini-3.5-flash-lite` |
| `MODEL_REASONING_EFFORT` | `low` |
| `DATASETFIT_HOSTED` | `1` |
| `DATASETFIT_STATE_PATH` | `/tmp/datasetfit/state.sqlite3` |
| `DATASETFIT_STATE_PERSISTENCE` | `ephemeral` |
| `DATASETFIT_INITIALIZE_STATE` | `1` |
| `DATASETFIT_LIVE_ENABLED` | `0` initially |

Initialization creates a missing state store at startup; it must not reset an existing store or recreate one during a request after a storage failure. Configuration health means that settings are present. It is not proof that either provider authenticated successfully.

Keep `DATASETFIT_LIVE_ENABLED=0` through deployment and offline/provider smoke checks. Once those pass, change it to `1` for the controlled full acceptance test. Keep public fresh audits enabled only after that test passes. Set it back to `0` whenever provider access, quota handling, ownership, or storage is uncertain.

## Public-use limits and storage behavior

The hosted defaults are one active audit and one application worker, with daily accepted-attempt allowances of **3 per browser session, 5 per client IP, and 20 globally**, resetting at midnight UTC. Accepted attempts consume allowance even when a provider fails. Each audit has an application budget of **four minutes, eight model calls** (one question interpretation plus at most seven research rounds), and **twelve MCP calls**, including independent route lookups. Sample downloads remain bounded to 256 KiB and inspections to 200 rows; conclusions concern that inspected sample.

Fresh run access lasts at most **24 hours**. Expired rows are cleaned up during state-store operations and by a 60-second cleanup task while the server is running; this is not guaranteed physical erasure at an exact wall-clock instant while a host is stopped. Browser ownership applies to fresh run JSON and its downloads. Intentionally public, committed evidence snapshots remain shareable and are not private user runs.

Render Free has an ephemeral filesystem, sleeps after 15 idle minutes, and can restart at any time. The free SQLite store therefore does **not** preserve run access, sessions, or daily counters across a filesystem reset. An active audit may stop. Download needed reports promptly. The stated daily limits apply to the current store and are not a durable spending cap across redeployments. A billing-disabled model project prevents model billing, while Produck's own credits and provider limits still apply. Render grants 750 shared monthly free instance hours; quota exhaustion or unusually high outbound API traffic can suspend service. [Render Free limitations](https://render.com/docs/free)

## Client-IP trust

The launcher disables Uvicorn proxy-header rewriting. Do not enable blanket `--forwarded-allow-ips='*'`, and do not trust the first value of an arbitrary `X-Forwarded-For` header. Render's current guidance describes `CF-Connecting-IP` for requests arriving through its public Cloudflare edge and warns that private-network ingress is a different trust boundary. After verifying that this deployment receives public traffic through that edge, set `DATASETFIT_CLIENT_IP_SOURCE=render-cloudflare` and confirm that Render supplies `RENDER=true`; the application requires both. Do not set these trust flags for direct/local traffic. Malformed or multi-value addresses must be rejected. Retain the global/concurrency controls independently of IP fairness. [Render proxy guidance](https://render.com/articles/host-pocketbase-on-render), [FastAPI proxy guidance](https://render.com/articles/fastapi-production-best-practices)

## Acceptance evidence before publishing a live URL

Record the deployment's actual URL, commit, date, and test outcome. Never include keys, session-cookie values, raw provider errors, or private questions in public evidence.

1. **Offline checks:** run the backend suite and frontend behavior tests from the repository. Confirm that live-disabled requests start no work and missing/broken state fails closed.
2. **Model compatibility:** verify a text response and a function-call/result continuation using the configured model, endpoint, reasoning setting, and 2,400-token cap. Record reported token usage and leave unavailable metrics unknown.
3. **Fresh full audit:** freeze a new public research question before running it through the deployed UI. Retain the original request, actual Produck discovery/execution receipts, sample checks, usage, report, and eligible loader. A partial result is valid evidence of a limitation, not a passing analysis. A saved replay does not satisfy this check.
4. **Independent browser ownership:** create a fresh run in browser A. In an independent profile/private browser B without A's cookie, request that exact fresh run's JSON, report, and loader URLs. All must be inaccessible without revealing whether another user's run exists. Confirm A retains access. Separately confirm the intentionally public Evidence Lab replays still work.
5. **Admission controls:** test same-origin request requirements, the disabled-live switch, concurrency refusal, daily-limit refusal, and storage failure using offline tests first. Do not burn the public model quota merely to prove a counter works. Check that a rejected request makes no model/MCP call and that the UI does not silently resubmit.
6. **Free-host behavior:** observe a restart or redeploy, verify the honest ephemeral-state message and expired/interrupted-run behavior, and recheck health. Test edge client-IP handling with controlled dummy forwarded headers. Keep public access disabled if the expected trust boundary is not established.
7. **Public browser review:** at desktop and narrow widths, submit one permitted fresh question, follow its progress, open the report, and verify any loader against its bounded source sample. Publish the actual live URL only after this passes; retain the static demo as a labeled fallback.

From a fresh checkout with dependencies installed, the ordinary offline commands are:

```sh
python -m unittest test_engine.py
python -m unittest discover -s tests
node --check static/app.js
node --test tests/test_ui.cjs
```

## Competitiveness

DatasetFit's strongest case is a useful pre-analysis decision: preserve the question, expose a mismatch before analysis, and suggest an evidence-based next step without silently changing the goal. Its question contract, contrasting captured outcomes, real multi-service receipts, bounded reproducible loader, and honest uncertainty give judges concrete behavior to examine. A reliable fresh public audit makes that case easier to assess.

Dataset search and profiling are established ideas; this is not a claim of a world-first product. The workflow's coherence and demonstrated reliability matter more than adding services for their own sake. Winning remains uncertain because the competing entries and judges' comparisons are unknown. No unpublished scoring weights, rankings, or odds are assumed.
