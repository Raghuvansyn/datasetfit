# DatasetFit

**Check whether a dataset supports your question before building an analysis on it.**

DatasetFit turns a research brief into a reviewable audit: proposed requirements, source evidence, inspected sample values, specific gaps, suggested next steps, and a reproducible Python loader. It records the question interpretation **before searching**, so proposed requirements can be checked against the original brief.

The strongest demonstration is a counterexample: the standard Gapminder table has all the requested columns, yet its documented five-year observations cannot support daily analysis. A second real audit finds daily observations in UCI Bike Sharing data. Both retain verified Exa and Firecrawl execution through Produck MCP.

[Two-minute judging guide](JUDGING_GUIDE.md) · [Submission write-up](SUBMISSION_WRITEUP.md) · [Validation record](VALIDATION.md)

## Run without credentials

Use Python **3.11 or later**. The local validation environment uses Python 3.13. From this repository's root:

```sh
git clone https://github.com/Raghuvansyn/datasetfit.git
cd datasetfit
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8765 --workers 1
```

If you already downloaded the repository, skip the first two commands. On Windows, activate with `.venv\Scripts\Activate.ps1` in PowerShell instead. The interface is plain HTML/CSS/JavaScript and needs no frontend build or package installation. Dependency installation needs internet; the fixture demo and saved evidence replay need no model account, Produck key, or live provider calls.

Open [DatasetFit locally](http://127.0.0.1:8765). The **Evidence lab** offers captured live audits. Use the synthetic sample demo to exercise parsing, missing fields, duplicates, and an unavailable download. Fixtures are explicitly labeled and are not evidence of a live integration.

## Review the saved real audits

These links open bundled historical results. They do not start new research or consume model/Produck credits.

| Audit | Open in the running app | Evidence |
| --- | --- | --- |
| Daily bike demand | [Replay Bike Sharing](http://127.0.0.1:8765/?run=a323adc79cc949be8bf87c51a3b569a8#results) | [Report](evidence/bike-demand-recheck-report.md) · [Run JSON](evidence/run-a323adc79cc949be8bf87c51a3b569a8.json) |
| Daily analysis from Gapminder | [Replay the mismatch](http://127.0.0.1:8765/?run=449a9b1b38024e25ab15b0aac87e6de6#results) | [Report](evidence/gapminder-daily-limits-report.md) · [Run JSON](evidence/run-449a9b1b38024e25ab15b0aac87e6de6.json) |
| Delhi air quality | [Replay the first attempt](http://127.0.0.1:8765/?run=cd11d3da3d4444a2a9478a4ae0505288#results) | [Report](evidence/delhi-air-quality-report.md) · [Run JSON](evidence/run-cd11d3da3d4444a2a9478a4ae0505288.json) |

The bike audit inspected 200 daily rows and all five requested fields. The Gapminder audit identified the resolution mismatch using source documentation and sample observations; it also recovered from a real Firecrawl HTTP 502. The failure and subsequent HTTP 200 receipts remain visible. Sample absence alone never proves absence from the full dataset.

A third live attempt used a [brief frozen before discovery](evidence/delhi-air-quality-brief.json): compare Delhi's daily PM2.5 during January–June 2019 and identify valid daily observations per month. The first attempt verified Exa and Firecrawl but could not download the candidate CSV. It inspected **zero rows**, leaving Delhi coverage and monthly counts unverified. Successful search/scrape receipts do not establish that the data answers the question. This held-out brief was selected by the project team; it is not an external user testimonial.

Two later bounded download checks succeeded without changing the fetcher or question; the cause of the initial failure is unconfirmed. The [separately recorded local recheck](evidence/delhi-download-recheck.json) inspected 200 rows; its **saved preview shows Ahmedabad in 2015**, not the requested Delhi period in 2019. That prefix cannot establish whether the full file contains the requested observations, so Delhi coverage and monthly counts remain unknown. These checks made no model or MCP calls and did not replace the original partial run.

Download reports from the replays, or a loader when an eligible sample was inspected. The first Delhi attempt has no inspected sample and therefore no loader. Downloading is local; **running a live loader fetches its public source again**, without model or Produck calls. The loader uses the same bounded parser, returns at most 200 rows, retains the original brief, and detects missing previously observed columns. [Recorded loader verification](evidence/readiness-loader-verification.json).

## What can I do instead?

Candidate results include specific next-step advice derived deterministically from recorded checks. Each suggestion explains the blocker, names an action, and cites the supporting evidence. Goal-preserving advice retains permitted-source restrictions; changing the source or dataset requires the user's choice. A proposal that changes the question is explicitly marked as a scope change; it never replaces the original brief or turns an unsupported request into a passing result.

These are suggestions to review, not completed repairs. Displaying them makes no additional model or provider calls and does not automatically search, fetch more data, impute missing values, or relax requirements. Historical replays derive advice from the saved checks when displayed; their underlying snapshots and original execution history remain unchanged. The bundled Markdown reports were regenerated to include current advice, while their original run JSON remains unchanged. Bounded sample evidence can justify investigating a gap; it cannot establish complete coverage or prove that an alternative will work.

## How it works

1. Preserve the original question, geography, dates, fields, and time resolution. Create a bounded, reviewable question contract before discovering data.
2. Initialize Produck's hosted MCP router and load its actual `search` and `execute` tool descriptions. The agent discovers routes dynamically.
3. Python verifies route metadata and constructs each execution call. Only public GET routes and vetted public-data search/scrape operations are allowed. Matching route IDs and provider HTTP 2xx receipts establish successful service use.
4. Inspect up to three public CSV or flat JSON samples. Check proposed field mappings, numeric/date values, missing cells, duplicates, observed time precision, interval overlap, and exact geographic text in appropriate columns.
5. Return evidence, limitations, grounded next-step suggestions, execution history, measured usage, and downloadable artifacts.

The app caps research rounds, MCP calls, elapsed time, bytes, rows, and columns. It validates public sample URLs and redirects, blocks private network destinations, and never executes downloaded data as code. [Implementation details](BACKEND_NOTES.md).

Use **Start a new audit** to clear the example, its filters, and displayed results, then type your own dataset question. This only resets the workspace; it does not delete saved audits or start a request. **Setup details** is collapsed by default and explains the configured model backend when opened. The short status above it shows whether live audits are configured.

## Configure a new live audit

Create a Produck router API key using the [official quickstart](https://agentic.tryproduck.com/quickstart). The optional coding plugin is separate from the application's MCP integration.

The verified local planner uses a supported, signed-in Codex CLI. Configure it on your own machine; subscription limits still apply:

```sh
export MODEL_BACKEND=codex
export CODEX_BIN=/absolute/path/to/codex
export PRODUCK_API_KEY_FILE=/absolute/path/to/private/produck.key
```

Then start or restart the server. The key file stays outside the repository. `PRODUCK_API_KEY` can be supplied through the server environment instead. Codex proposes structured actions in an isolated workspace; Python owns the Produck connection. The app never reads or exports Codex authentication files. See [local Codex setup](CODEX_RUNTIME.md).

A separate `MODEL_BACKEND=api` adapter is implemented but **not live-validated**. It requires `MODEL_API_KEY`, `MODEL_NAME`, and an HTTPS `MODEL_BASE_URL` supporting OpenAI-compatible Chat Completions, function tools, and `max_completion_tokens`. See [.env.example](.env.example); `.env` files are not loaded automatically. Health reports configuration availability, not a successful authentication check.

## Run the checks

```sh
python -m unittest -v test_engine
python -m unittest discover -s tests -v
node --check static/app.js
node --test tests/test_ui.cjs
```

Node is needed for the frontend checks. The current version passed **96 backend tests on both Python 3.11 and 3.13 locally**, plus **10 frontend behavior tests** and JavaScript syntax checks. The [GitHub Actions workflow](https://github.com/Raghuvansyn/datasetfit/actions/workflows/tests.yml) runs the same checks on both Python versions; follow that link for the latest CI status. See the [validation record](VALIDATION.md) for each recorded check's scope. Tests use fixtures and mocks: no credentials, real model requests, or provider credits. The [workflow configuration](.github/workflows/tests.yml) installs dependencies over the network; its tests do not call live services.

Model tokens come from reported usage. Missing totals stay unknown; known input/output counts are labeled partial when measurements are incomplete. Costs and Produck credits are not inferred from tokens.

DatasetFit is a local, single-user prototype. It has no deployed authentication or production persistence. Sample checks do not establish complete coverage, semantic equivalence, units, licensing, provenance, or causal validity. The report makes those boundaries explicit so an analyst can decide what to investigate next.
