# DatasetFit

**Check whether the data supports your question before investing in analysis.**

[Open the live app](https://datasetfit-live.onrender.com) · [Watch the narrated demo (1:52)](https://datasetfit-research-lab.snappybunch128.chatgpt.site/demo/) · [Two-minute judging guide](JUDGING_GUIDE.md)

DatasetFit turns a research brief into reviewable requirements, source evidence, bounded sample checks, concrete gaps, next-step advice, and a reproducible Python loader. It records the proposed interpretation before searching and preserves the original question throughout.

The useful counterexample is Gapminder: the requested columns exist, but documented five-year observations cannot support daily analysis. DatasetFit makes that mismatch visible and distinguishes advice that preserves the goal from advice that changes it.

## Current release — January 1, 2027

Runtime **`d6e9d3a4d00c796f3ba3223b8461b0e72e0cf3ef`** is confirmed live on Render. [Both CI jobs passed](https://github.com/Raghuvansyn/datasetfit/actions/runs/53119905645): **215 backend tests on each of Python 3.11 and 3.13**, plus **34 frontend tests**. Features remain frozen.

**Two fresh public audits completed on this runtime.** Downloaded loaders reproduced the inspected samples. Earlier failures remain separately recorded in the [planner reliability record](PLANNER_RELIABILITY.md).

| Current-release check | Status and record |
| --- | --- |
| Fresh open-ended penguin audit | Completed: 200 rows/eight columns, 199 finite values per requested measurement, partial fit; verified Exa and Firecrawl; six model requests/six MCP calls, 35,194 reported tokens. [Audit](evidence/final-hosted-penguins.json) · [Report](evidence/final-hosted-penguins-report.md) |
| Penguin report/loader and ownership | Owner-session HTTPS downloads and independent loader execution reproduced 200 rows/eight columns, missing markers and numeric counts. Unrelated clients received 404 for JSON/report/loader. [Loader verification](evidence/final-hosted-penguins-loader.json) |
| Fresh Gapminder mismatch audit | Completed: 200 rows/six columns, all explicit fields present, but requested daily coverage remained partial with observed year precision. Exa and Firecrawl verified; one temporary model error recovered within seven requests/six MCP calls. Known tokens 42,792; exact total unknown. [Audit](evidence/final-hosted-gapminder.json) |
| Hosted smoke checks | Passed health, synthetic audit, report/loader responses, all three saved captures, secure HttpOnly ownership and unrelated-client 404 checks. [Record](evidence/final-release-smoke.json) |
| Browser and video | 390-pixel form/results fit without horizontal overflow; sample UI completed and Start a new audit cleared the workspace. Public video loaded (112 seconds); visuals/captions reviewed. Independent audio listening was unavailable. See the scoped browser/download record. [Browser](evidence/final-release-browser.json) · [Video](evidence/final-release-video.json) |

[Final readiness record](FINAL_READINESS.md) Records the acceptance scope, preserved failures, free-host limits and submission artifacts.

## Try online — no setup

Open [DatasetFit](https://datasetfit-live.onrender.com), choose **Start a new audit**, and enter a public-data question. No installation, account, or visitor-supplied API key is needed. An accepted audit has a four-minute budget. The free host may wake slowly; **Retry connection** checks connectivity and can resume a known run without resubmitting the audit.

Use public research information only: questions reach the model, Produck, and downstream providers; free Gemini processing may improve Google products. The service permits **3 accepted attempts/session/day, 5/IP/day, 20 globally/day, and one active audit**. Fresh results are browser-session private for at most 24 hours. Free-host resets can erase runs, sessions, and counters; download useful reports promptly. These limits are not a durable spending cap. [Hosting details](HOSTED_DEPLOYMENT.md).

The [static fallback](https://datasetfit-research-lab.snappybunch128.chatgpt.site) contains three captured audits, a labeled synthetic sample, and available downloads. It cannot execute a new question and makes no model/Produck calls. The narrated video uses labeled historical captures.

## Review historical evidence

These records keep their original dates and outcomes. Replaying them does not start new research.

| Recorded check | What it establishes |
| --- | --- |
| [Gapminder daily-resolution mismatch](evidence/gapminder-daily-limits-report.md), December 30, 2026 UTC | Requested columns were present, but source-documented five-year observations could not support daily analysis. Exa/Firecrawl receipts retain a real 502 and recovery. |
| [Bike Sharing](evidence/bike-demand-recheck-report.md), December 30, 2026 UTC | All five explicit fields and 200 daily sample rows were inspected; complete coverage and meaning remained unverified. |
| [Delhi air quality](evidence/delhi-air-quality-report.md), December 30, 2026 UTC | Providers executed but the download failed: zero inspected rows and no loader. A [separate local download recheck](evidence/delhi-download-recheck.json) later showed a sample preview from Ahmedabad in 2015, leaving requested Delhi 2019 coverage unknown. |
| [Browser-submitted penguins](evidence/hosted-acceptance.json), December 31, 2026 IST | Verified Exa/Firecrawl execution and 200 rows/eight columns; 199 finite values per requested measurement. [Browser-downloaded loader verification](evidence/hosted-loader-verification.json) is separate from later API-client checks. |
| [Earlier deployed penguins](evidence/reliability-patch-live-verification.json), January 1 on `d284fd3` | Open-ended question without a supplied URL; two verified providers, 200 rows/eight columns, partial fit. [Independent loader check](evidence/reliability-patch-loader-verification.json) used an owner-session HTTPS client. |

Earlier [model-service failures](evidence/hosted-penguins-failed-attempt.md) and the [GitHub-preview failure and exact-URL regression](RELIABILITY_PATCH.md) remain recorded. That earlier deployed penguin run selected an already-raw URL; the separate public-download regression exercised preview normalization. Neither establishes reliable discovery for every question. The [historical Iris audit](evidence/iris-reverification-report.md) and [loader check](evidence/iris-loader-verification.json) are additional local evidence.

## How Produck fits into the agent

1. Preserve the question, geography, dates, required fields, and time resolution; propose a bounded question contract before discovery.
2. Load Produck's actual hosted MCP tool descriptions. The planner discovers service and route capabilities through the router.
3. Python constructs calls from validated proposals and independently checks route metadata. Public GET routes and the vetted Exa search/Firecrawl scrape routes remain the only permitted execution paths. Matching route IDs and successful HTTP receipts establish service use.
4. Inspect up to three public CSV/flat-JSON samples, bounded to 256 KiB and 200 rows each. Check field mappings, values, missing cells, duplicates, observed time precision, requested interval overlap, and geographic text.
5. Return findings, remaining unknowns, advice, measured usage, a report, and an eligible Python loader.

The app enforces model/MCP/time/size limits, checks public URLs and redirects, blocks private destinations, and never executes downloaded data as code. Health reports configuration, not guaranteed provider authentication or capacity. [Implementation](BACKEND_NOTES.md) · [Route policy](route_policy.py).

**What can I do instead?** derives concise advice from recorded checks. It cites the blocker and marks proposed question changes. It preserves source restrictions, makes no extra service calls, and does not execute repairs or modify the saved brief. Historical advice is derived when displayed; original run snapshots remain unchanged.

A live loader re-fetches its public source only when separately executed. It returns a bounded sample, preserves the original brief, and rejects missing previously observed columns; it does not detect every schema change. Sample checks cannot certify full coverage, units, meaning, licensing, individual uniqueness, or causality. Unknown token costs and Produck credits remain unknown.

## Run locally

Use Python **3.11 or later**. From the repository root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8765 --workers 1
```

On Windows, activate with `.venv\Scripts\Activate.ps1`. Open [DatasetFit locally](http://127.0.0.1:8765). The synthetic demo and historical replays need no credentials or provider calls; dependency installation needs internet. No frontend build is required.

For fresh research, configure Produck and the model backend through [.env.example](.env.example); `.env` files are not loaded automatically. Hosted mode uses an OpenAI-compatible API planner. The separately verified [local Codex workflow](CODEX_RUNTIME.md) remains available. Credentials stay server-side and outside the repository. [Produck quickstart](https://agentic.tryproduck.com/quickstart).

## Run the checks

```sh
python -m unittest -v test_engine
python -m unittest discover -s tests -v
node --check static/app.js
node --test tests/test_ui.cjs
```

Node is needed only for frontend checks. Offline tests use fixtures and mocked transports, not provider credits. Current release counts are **215 backend per Python version and 34 frontend tests**; [CI](https://github.com/Raghuvansyn/datasetfit/actions/runs/53119905645) and the [final readiness record](FINAL_READINESS.md) distinguish offline checks from actual service execution.
