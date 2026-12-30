# DatasetFit

**Check whether a dataset supports your question before building an analysis on it.**

DatasetFit turns a research brief into a reviewable audit: proposed requirements, source evidence, inspected sample values, specific gaps, and a reproducible Python loader. It records the question interpretation **before searching**, so the agent cannot quietly change the requirements to suit whichever dataset it finds.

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

Open [DatasetFit locally](http://127.0.0.1:8765). The **Evidence lab** offers two captured live audits. Use the synthetic sample demo to exercise parsing, missing fields, duplicates, and an unavailable download. Fixtures are explicitly labeled and are not evidence of a live integration.

## Review the saved real audits

These links open bundled historical results. They do not start new research or consume model/Produck credits.

| Audit | Open in the running app | Evidence |
| --- | --- | --- |
| Daily bike demand | [Replay Bike Sharing](http://127.0.0.1:8765/?run=a323adc79cc949be8bf87c51a3b569a8#results) | [Report](evidence/bike-demand-recheck-report.md) · [Run JSON](evidence/run-a323adc79cc949be8bf87c51a3b569a8.json) |
| Daily analysis from Gapminder | [Replay the mismatch](http://127.0.0.1:8765/?run=449a9b1b38024e25ab15b0aac87e6de6#results) | [Report](evidence/gapminder-daily-limits-report.md) · [Run JSON](evidence/run-449a9b1b38024e25ab15b0aac87e6de6.json) |

The bike audit inspected 200 daily rows and all five requested fields. The Gapminder audit identified the resolution mismatch using source documentation and sample observations; it also recovered from a real Firecrawl HTTP 502. The failure and subsequent HTTP 200 receipts remain visible. Sample absence alone never proves absence from the full dataset.

Download a report or loader from either replay. Downloading is local; **running a live loader fetches its public source again**, without model or Produck calls. The loader uses the same bounded parser, returns at most 200 rows, retains the original brief, and detects missing previously observed columns. [Recorded loader verification](evidence/readiness-loader-verification.json).

## How it works

1. Preserve the original question, geography, dates, fields, and time resolution. Create a bounded, reviewable question contract before discovering data.
2. Initialize Produck's hosted MCP router and load its actual `search` and `execute` tool descriptions. The agent discovers routes dynamically.
3. Python verifies route metadata and constructs each execution call. Only public GET routes and vetted public-data search/scrape operations are allowed. Matching route IDs and provider HTTP 2xx receipts establish successful service use.
4. Inspect up to three public CSV or flat JSON samples. Check proposed field mappings, numeric/date values, missing cells, duplicates, observed time precision, interval overlap, and exact geographic text in appropriate columns.
5. Return evidence, limitations, execution history, measured usage, and downloadable artifacts.

The app caps research rounds, MCP calls, elapsed time, bytes, rows, and columns. It validates public sample URLs and redirects, blocks private network destinations, and never executes downloaded data as code. [Implementation details](BACKEND_NOTES.md).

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
```

Node is needed only for the optional JavaScript syntax check. The recorded local suite has **83 passing backend tests**, plus frontend syntax and browser checks. Tests use fixtures and mocks: no credentials, real model requests, or provider credits. The [GitHub Actions workflow](.github/workflows/tests.yml) runs the offline suite on Python 3.11 and 3.13 and checks JavaScript syntax. Its dependency installation uses the network; its tests do not call live services.

Model tokens come from reported usage. Missing totals stay unknown; known input/output counts are labeled partial when measurements are incomplete. Costs and Produck credits are not inferred from tokens.

DatasetFit is a local, single-user prototype. It has no deployed authentication or production persistence. Sample checks do not establish complete coverage, semantic equivalence, units, licensing, provenance, or causal validity. The report makes those boundaries explicit so an analyst can decide what to investigate next.
