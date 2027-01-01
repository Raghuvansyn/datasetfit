# Validation record

Current January 1 release verification: [Final readiness](FINAL_READINESS.md). The dated checkpoints below remain historical evidence.
## Public hosted acceptance — December 31, 2026 IST

The [live Render application](https://datasetfit-live.onrender.com) completed a fresh browser-submitted public-data question on commit `32f2d2aaece176ec321db67387b729e73fef35da`, using Gemini 3.5 Flash Lite through the API planner and Produck's hosted MCP router. The visitor supplied no credentials. [Acceptance record](evidence/hosted-acceptance.json).

Run `df0f892528914e9dab77cc6eef849cf2` asked whether Palmer penguin bill length and body mass can be compared across species, with missing measurements checked first. The agent recorded its question interpretation before discovery, verified one Exa HTTP 200 and two Firecrawl HTTP 200 execution receipts, and inspected **200 rows/eight columns**. All three explicit fields were present. Each numeric measurement had **199 finite values out of 200**, so the run completed while candidate fit remained **partial**. Blank-cell checks count blank strings; nonblank `NA` markers are caught by numeric checks. Model prose about total source size is not an independently validated dataset total.

Measured usage was **8 model requests, 8 MCP calls, and 1 sample fetch**, with **75,477 input + 763 output = 76,240 tokens** reported by the provider. Monetary cost and Produck credit consumption remain unknown. [Downloaded report](evidence/hosted-penguins-report.md) · [Downloaded loader](evidence/hosted-penguins-loader.py).

A [separate execution of the downloaded loader](evidence/hosted-loader-verification.json) re-fetched the public source, returned 200 rows/eight columns, matched the displayed first row, preserved the fourth row's `NA` markers, and reproduced both 199/200 finite counts. It used no model or MCP calls. This confirms the same bounded sample, not whole-dataset validity. An independent HTTP client received **404** for this fresh run's JSON, report, and loader.

The first browser attempt, `bc5e1fa45f454ccd81c8988f806642a3`, failed with `model_unavailable` after one model request and before any MCP call. The deployed version did not record a safe provider HTTP status. Its [failure report](evidence/hosted-penguins-failed-attempt.md) remains alongside the successful later attempt. A later bounded model-5xx retry implementation and its offline tests must not be attributed to the earlier success.

Earlier deployed [session checks](evidence/hosted-session-verification.json), on commit `8df8ddd3dde056b9d80ff021dea248c850a521b2`, used a fixture without provider calls: the owning client accessed JSON/report/loader, an independent client received 404, the public Iris capture remained accessible, and paused live admission returned 409. The session cookie had Secure and HttpOnly attributes. The successful live UI was reviewed at 1280 pixels with document width 1280 and at 390 pixels with document width 390. Both artifact download controls worked. These are browser viewport checks, not physical-device testing.

## Current offline and deployment scope

- **174 backend tests pass locally on Python 3.11 and 3.13:** 9 engine plus 165 discovered tests. **25 frontend behavior tests**, JavaScript syntax, and static-export regressions also pass.
- CI for the accepted deployment commit `32f2d2aaece176ec321db67387b729e73fef35da` passed **165 backend tests**. The nine additional local regressions belong to subsequent retry/error-handling work; consult [GitHub Actions](https://github.com/Raghuvansyn/datasetfit/actions/workflows/tests.yml) for newer commit results.
- Offline hosted checks cover run/download ownership, same-origin admission, atomic daily/concurrent limits, retention and interrupted runs, public captures, fail-closed storage, and the live-pause switch. UI tests cover hosted notices, health-only cold-start retry, session boundaries, and 429/503 handling without automatic job resubmission.
- The free live service has a four-minute, eight-model-request, twelve-MCP-call budget per audit; limits are 3 accepted attempts/session/day, 5/IP/day, 20 globally/day, and one active audit. Access lasts at most 24 hours. Free-host resets can erase runs, sessions, and counters; quotas are not durable across resets. Cold starts can exceed 50 seconds.
- The [Sites fallback](https://datasetfit-research-lab.snappybunch128.chatgpt.site) remains a static captured-audit and fixed-sample viewer. Published Sites version 3 exposes **Open live app** and **Run fresh audit** links to Render; the static export itself runs no fresh question.

See [hosted deployment and acceptance scope](HOSTED_DEPLOYMENT.md). One successful fresh question establishes this observed path, not broad reliability or complete dataset suitability. Historical local Codex results below describe their own executions and are separate from hosted API evidence.

## Earlier baseline (historical)

- 83 backend tests covering the engine, HTTP contract, data boundaries, usage, local planner isolation, controlled route execution, provider-receipt evidence, and exported live-parser consistency.
- Frontend JavaScript syntax and referenced HTML element checks.
- Desktop Chrome: open local page → Try sample demo → completed run with three distinct outcomes → expand sample table.
- Chromium DevTools at 320-, 390-, and 768-pixel CSS widths: inspected the saved audit, result cards, and sample table. These are viewport and touch-emulation checks, not physical-device testing.
- At 320 pixels, input/date fields stacked within the viewport, the saved Gapminder replay button opened the results, and the result heading and status badge fit. A touch-emulated horizontal drag across the expanded sample table reached the rightmost `gdpPercap` column without scrolling the whole page sideways. Starting **Try sample demo** completed the fixture run and cleared the saved-replay banner.
- At 768 pixels, the header, introduction, three-column date/form layout, and two-card comparison fit within the viewport.
- In-process HTTP checks: report and loader downloads; actual execution of the exported fixture loader produces the expected rows without network access.
- Missing live credentials produce a clear 409 and create no live run.
- Mocked provider errors do not expose raw secret-bearing text.
- Failed, cancelled, or partially reported model calls invalidate complete token totals while preserving known subtotals.
- Malformed/truncated CSV and JSON, missing or colliding headers, sparse JSON, numeric zeroes, boolean values, long strings, and nested values have regression coverage.
- Public-fetch checks cover private/mixed DNS, unsafe redirects, malformed URLs, byte caps, and remaining timeout before TLS.

Tests used an isolated Python 3.13 environment with MCP 2.4.1, FastAPI 0.170.6, and Uvicorn 0.58.0. Demo and mocked tests made no real model or Produck calls.

For publication, a separate clean source copy was tested in a newly created Python 3.13 virtual environment. Dependencies were downloaded from PyPI using `requirements-lock.txt`; `pip check` found no broken requirements. All 83 backend tests passed with an empty process environment except `PATH` and bytecode suppression. The copied frontend passed `node --check static/app.js`, and the portable launcher passed `zsh -n`. This check reused neither the development virtual environment nor private credentials and made no model or Produck calls.

The lock was subsequently checked on an actual Python 3.11.15 interpreter in a fresh macOS ARM64 virtual environment. The original `rpds-py==2026.12.2` pin requires Python 3.12, so the corrected lock selects `rpds-py==2026.9.1` for Python 3.11 and retains `2026.12.2` for Python 3.12 or later. All other pins are unchanged. A clean install from the corrected lock succeeded, `pip check` found no broken requirements, and all 83 backend tests passed (9 engine tests and 74 additional tests). These were offline tests with no model or Produck calls; this local Python 3.11 result does not substitute for a completed Linux GitHub Actions run.

The subsequent [GitHub Actions run 52804220538](https://github.com/Raghuvansyn/datasetfit/actions/runs/52804220538) completed successfully on commit `d6ba55b4e0a7f5e85ab24b07bcd7896a52d08719`. Both Linux jobs, Python 3.11 and 3.13, passed all 83 backend tests and frontend syntax checks. This is the published baseline before the next-step-advice extension; its passing result must not be attributed to later, untested changes.

Separate authorized live checks passed: Produck authentication and tool discovery; public GitHub, Exa, and Firecrawl provider execution; and a tool-free structured planning call using the existing Codex ChatGPT login. [Manual provider receipts](evidence/manual-live-checks.json) retain the initial Exa HTTP 502 as well as three subsequent HTTP 200 responses. These checks are not themselves a complete autonomous application run.

## Completed autonomous live audit

Run `d8ad2813b5634dd6858049832b9a98f4` completed on December 30, 2026, at approximately 21:01 IST. It used six local Codex planner invocations, seven MCP calls including route verification, three successful provider executions across Exa and Firecrawl, and one public sample download. The deterministic validator inspected 200 rows and six columns, found all five required fields, and found no empty cells or duplicate rows within that sample. Full-dataset suitability and licensing remain unverified.

The exported Python loader was executed against the real public CSV. It returned 200 rows with all six columns, and its first five rows exactly matched the app's saved preview. It embeds the same bounded parser as the app. The completed run, provider receipts, report, and loader are saved under `evidence/`.

The browser displayed the completed live audit and verified both providers. Per-run model cost and Produck credit use remain unmeasured.

## Readiness improvements and additional real runs

The latest code adds a reviewable question contract before discovery, sample field/type checks, day/month/year precision, conservative geographic matching, exact original-brief preservation, and loader detection of missing previously observed columns. Offline tests include a complete mocked HTTP-502 recovery sequence and refusal to invent success when all providers fail. Compatible year/month fields no longer override a precise date; conflicting time columns are treated as ambiguous.

Two additional autonomous runs used Exa and Firecrawl through Produck, with public receipts saved in [readiness-acceptance.json](evidence/readiness-acceptance.json):

- **Bike demand** (`f5758fdd3168465990d14087a93ca0fa`): found a real public UCI Bike Sharing CSV mirror, inspected 200 rows and 16 columns, and found all five explicitly requested fields. Its first question interpretation failed validation, so semantic mapping and the nonstandard `dteday` date column remained unverified. This is a recorded limitation, not a fully passing interpretation test. Seven planner invocations and seven MCP calls; known input 71,737 and output 1,261 tokens.
- **Gapminder daily mismatch** (`449a9b1b38024e25ab15b0aac87e6de6`): recorded the question contract before discovery, found the four requested columns, and distinguished yearly observations from the requested daily resolution. Source documentation describes five-year intervals and no 2000 observations. The deterministic sample check correctly avoided asserting whole-dataset absence solely from the first 200 rows. The agent encountered a real Firecrawl HTTP 502, retried within the budget, and obtained HTTP 200; both receipts are retained. Eight planner invocations and eight MCP calls; known input 108,934 and output 1,479 tokens.

The corrected interpretation prompt passed a separate tool-free check and then a **full bike-demand recheck** (`a323adc79cc949be8bf87c51a3b569a8`). That run recorded five question concepts before discovery, verified Exa and Firecrawl, and validated daily `dteday` observations across all 200 inspected rows (January 1–July 19, 2011). All five explicit fields were present. It used seven planner invocations, seven MCP calls, one sample fetch, and reported known subtotals of 73,624 input and 1,437 output tokens. The first failed interpretation remains preserved as historical evidence; the recheck is separate. See [recheck record](evidence/bike-demand-recheck.json) and [report](evidence/bike-demand-recheck-report.md). Desktop Chrome confirmed the new interpretation panel, restored original dates/fields/time resolution, distinct model assumptions, and real recovery trail.

Both new exported loaders were executed against the real public CSV sources. Each returned 200 rows, reproduced all five saved preview rows and column names, and retained the exact original brief. See [loader verification](evidence/readiness-loader-verification.json).

## Held-out Delhi air-quality attempt

The project team froze the [original brief](evidence/delhi-air-quality-brief.json) before discovery: “Can I compare daily PM2.5 air pollution in Delhi between January and June 2019, and identify how many valid daily observations each month provides?” The explicit request retained Delhi, January 1–June 30, 2019, daily resolution, and no supplied column names. This is a previously untested project-team brief, not external user feedback.

The first live attempt, [`cd11d3da3d4444a2a9478a4ae0505288`](evidence/run-cd11d3da3d4444a2a9478a4ae0505288.json), finished **partial**. It found an Air Quality India 2015–2020 `city_day.csv` candidate and verified Exa and Firecrawl execution, with four HTTP 200 provider receipts. The direct public sample download failed or timed out, and a Kaggle page yielded no useful extraction. No sample rows were inspected. Delhi PM2.5 coverage and valid daily-observation counts per month remain unverified; no successful analysis or complete coverage is claimed. See the [original report](evidence/delhi-air-quality-report.md).

The attempt used eight planner invocations, eight MCP calls, and one sample-fetch attempt. Reported subtotals were 92,868 input and 1,259 output tokens; complete token totals remain unknown. Search/scrape success is distinct from successful dataset inspection.

Two later bounded downloads of the same discovered URL succeeded without changing the fetcher or question. The first diagnostic took approximately 0.97 seconds and did not persist the fetched bytes. The [separately saved local sample recheck](evidence/delhi-download-recheck.json) took approximately 0.426 seconds, fetched the 256 KiB limit, and parsed 200 rows with 16 columns from that truncated prefix. Saved preview city values are Ahmedabad. The recorded time-coverage check spans January 1–July 19, 2015 across the 200 inspected rows. There were 169 nonempty numeric PM2.5 values and 549 empty cells across the 3,200 inspected cells. These figures describe the prefix, not Delhi or the requested 2019 period.

The original partial run remains unchanged. The two later download checks were local diagnostics, not new agent/MCP runs; neither used a model or MCP call. The saved diagnostic records its own single sample-fetch call. The reason for the original download failure is unconfirmed, and permanent source unavailability is not established. Delhi coverage stays unknown and monthly counts remain null. The resulting advice is to inspect a representative sample and investigate missing values/duplicates, not to infer absent Delhi records from the observed prefix.

## Next-step advice validation

The advice extension was visually reviewed in Chromium: a two-column advice layout at 768 pixels, single-column layouts at 390 and 320 pixels, and the supporting-check disclosure opened at 320 pixels. The sole-candidate desktop layout was corrected to use the available width. Opening the Delhi Evidence lab card showed **PARTIAL RESULTS**, no loader link, inspectable download advice, and saved usage. These observations are browser viewport checks, not physical-device validation. Switching the new feature view to the fixture demo was not rechecked in this browser review; the existing Node and API demo tests cover that behavior.

After adding deterministic advice and the source-restriction regression, the full local suite passed on both Python 3.11 and 3.13: **96 backend tests** per interpreter (9 engine tests and 87 additional tests), plus **4 frontend behavior tests** and JavaScript syntax validation. The added checks cover grounded advice, preservation of permitted sources, explicit question changes, unchanged historical snapshots, no automatic provider calls, and safe rendering. These results are local; the earlier linked GitHub Actions baseline covers the previous 83-test version.

The bike-demand recheck, Gapminder daily-limit, and Delhi Markdown reports were regenerated with the current report renderer to include deterministic advice. Their original run JSON snapshots were not changed. The added report advice is derived from recorded checks and is not evidence of another live run.

## Still unverified

- Reliability across a wider variety of unfamiliar questions and provider outages. The hosted penguins success does not erase its failed first attempt or earlier API interpretation failures.
- Full-dataset coverage, uniqueness of individuals, source licensing/provenance, units, semantic equivalence, and causal validity beyond the observed bounded evidence.
- Physical iOS/Android devices, sustained concurrent multi-user load, and long-duration operation across free-host resets. Session isolation has a deployed HTTP check; persistent storage is deliberately not provided by this free deployment.

Synthetic fixtures are interface/validator tests, not live integration evidence. Historical counts in the sections below describe those checkpoints and are superseded by the current counts above.

## Form clarity and fresh-audit flow

Technical backend information now lives inside a collapsed native **Setup details** disclosure, with a short availability status outside. **Start a new audit** clears all question/filter fields, resets time resolution, hides previous results and errors, removes the saved-run URL parameter, and focuses the question field. It makes no network request and does not change saved evidence. The button is disabled while an audit is active.

All **10 frontend behavior tests** pass, including the four existing cases and six additional reset/setup cases. They cover preservation of unrelated URL parameters and frozen saved snapshots, empty fields and cleared download links, edited resubmission, busy protection, and configured Codex/API, missing configuration, and unreachable-server states. JavaScript syntax and whitespace checks pass. The backend remains at 96 tests; the GitHub workflow runs the complete backend and frontend suites on Python 3.11 and 3.13.

Desktop Chrome verified that the Delhi replay clears to an empty focused question field, accepts a different question, removes the replay URL, and hides results. Setup details expanded and collapsed correctly. At a 320-pixel emulated viewport, the reset button fits and the setup explanation wraps within the form. These checks started no live research or model/provider call.


## Public judge demo deployment

A credential-free static export was published through Sites. The bundle contains three featured captured live audits and one fixed synthetic sample, generated with the same Python engine, next-step enrichment, report renderer, and loader generator used by the local app. Source snapshots, original requests, events, and usage remain unchanged. The public build makes no new model or Produck calls and cannot execute a custom question.

That public-demo checkpoint passed **100 backend tests on Python 3.11 and 3.13** (9 engine plus 91 boundary/export tests) and **15 frontend behavior tests**. Four new export tests cover the exact file/run allowlist, source immutability, forbidden external calls, fixture-loader behavior, absent Delhi loader, credential-shaped input rejection, and safe output replacement. Five new frontend tests cover static-only routing, rejected POST/unknown paths/IDs, fixed-sample behavior, replay/reset/downloads, and rejection of malformed or unfinished records. The existing ten local-mode tests continued to pass. CI also builds the static export on both Python versions.

Chrome review of the exact exported bundle confirmed the public notice, disabled fresh-audit control, real Gapminder replay and artifact links, synthetic sample, and Start a new audit reset. The notice and controls wrap at a 320-pixel emulated viewport; desktop layout was restored afterward. These are browser-emulation checks, not physical-device tests.

No model login, Produck key, backend process, or private local path is included in the deployment. Public-source and export scans passed. The current hosted model and runtime status is recorded at the top of this document; the static deployment does not validate fresh cloud planning.

## Independent re-verification and repairs

The published baseline was rechecked on December 31, 2026 IST. All 100 backend and 15 frontend baseline tests passed, but independent review identified four missing behaviors. API dates now require canonical YYYY-MM-DD before ordering. Reports include curated run errors and supporting source evidence, while withholding unknown raw error text. Terminal audits can export a report even when no candidate was found. Sample previews now expose up to all 60 bounded columns, including Bike Sharing's requested fields beyond the former first-ten-column limit; previews remain limited to five rows with horizontal scrolling.

After these fixes, **105 backend tests passed on both Python 3.11 and 3.13** (9 engine plus 96 regression/boundary/export tests), with **19 frontend behavior tests** and JavaScript syntax checks. The added regressions cover mixed date formats, report failures/evidence/escaping, empty terminal reports, unfinished-run download guards, requested Bike fields, and oversized hostile preview data.

One new live question was frozen before discovery: compare sepal length and width across the three Iris species with one row per flower. Run [`293199812b1c45b282d2a6c13091437e`](evidence/run-293199812b1c45b282d2a6c13091437e.json) completed using the local Codex planner and real Produck discovery/execution. Exa and Firecrawl had matching verified provider receipts. DatasetFit fetched the Zenodo CSV and inspected **150 rows and five columns**; the proposed length, width, and species fields were found. It reported no empty cells and one duplicate row, leaving interpretation, units, provenance, and suitability for review. Completion is not a claim of full suitability.

The live run used seven planner invocations, seven MCP calls, and one sample fetch. Reported subtotals were **78,031 input and 1,052 output tokens**; complete totals, monetary cost, and Produck credit consumption remain unknown. A [separate execution of the exported loader](evidence/iris-loader-verification.json) reproduced the saved preview and original brief, returning 150 rows and 50 observations per species. That loader check used no model or MCP calls. [Frozen brief](evidence/iris-reverification-brief.json) · [Report](evidence/iris-reverification-report.md).

At that checkpoint, the Sites build was solely a fixed synthetic demonstration and captured-evidence viewer. It remains the static fallback; the newer Render service and its fresh public browser acceptance are documented at the top. Captured replay evidence is never substituted for a new live execution.


## Final-response availability regression

The first post-release HTTP audit on commit `450a76613507f871c2b7aff1ae70f05434a0e278` verified Exa and Firecrawl, then received a real model **HTTP 503** on the eighth/final request. It inspected zero rows and failed; it is retained in [raw evidence](evidence/hosted-final-step-503.json) and the [failure report](evidence/hosted-final-step-503-report.md). The failure exposed a budget issue: an unused retry allowance was useless if all request slots had already been consumed.

The corrected scheduler reserves one of the eight requests for recovery. Normal API planning finishes by request seven; an earlier retry permits the final response at request eight. Focused regressions cover a final 503 followed by success with both provider receipts and an inspected sample, earlier retries, and rate/auth failures that must not retry. These mocked tests establish the budget behavior; they do not guarantee provider availability. The final deployed recheck is recorded separately from the earlier browser acceptance.


Final runtime release `632e4852a6e37b667da2e6c8ddb76cbad1680586` passed [both Linux CI jobs](https://github.com/Raghuvansyn/datasetfit/actions/runs/52849499772), each with 174 backend tests and 25 frontend tests. A fresh deployed HTTPS audit then completed with seven model requests, seven MCP calls, verified Exa/Firecrawl HTTP 200 receipts, and 200 inspected rows. The eighth model slot remained reserved and unused. Fit was partial; no full-dataset suitability is claimed. Its downloaded loader was byte-identical to the independently tested loader. See the [final release check](evidence/hosted-release-verification.json), [raw run](evidence/hosted-release-acceptance-run.json), and [report](evidence/hosted-release-report.md). The final 5xx recovery itself is covered by mocked regressions; no retry was needed in this successful live recheck.
