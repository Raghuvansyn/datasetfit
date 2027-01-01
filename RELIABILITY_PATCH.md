# January 1 reliability correction

This is a bug-fix release within the feature freeze. The question contract, audit scope, services, model budget, pricing tier, and product features are unchanged.

## GitHub file previews

A fresh audit selected `https://github.com/allisonhorst/palmerpenguins/blob/main/inst/extdata/penguins.csv`. That URL returned HTML, which the parser correctly rejected. The inspection step now recognizes eligible GitHub CSV/JSON file previews and requests GitHub's raw view of the **same file**, preserving the entire ref/path suffix. It never guesses a branch or substitutes a dataset.

Only credential-free HTTPS URLs on the exact GitHub host qualify. Unsupported query parameters, encoded separators, malformed paths, and control characters are not rewritten. Oversized URLs are rejected instead of silently truncated. The existing public-address validation, redirect checks, download size limit, and time budget still apply. There is one bounded sample fetch; HTML and unavailable data remain failures. The original preview appears in source evidence, the requested and final download URLs are recorded, and the exported loader uses the same raw-view URL.

The [public-HTTP regression](evidence/github-preview-recheck.json) rechecked the exact previously rejected URL using the patched local inspector: 200 rows and eight columns were inspected, and an independently executed exported loader reproduced the bounded sample and its `NA` markers. The original question was unchanged. This regression used real public downloads but **no model or MCP calls**; it is separate from deployed end-to-end acceptance.

## Temporary connection failures

The progress display previously stopped after one failed status request. The correction keeps numeric HTTP status even when a proxy returns HTML, and applies a bounded retry to transient **GET** status failures. The existing Retry connection control can resume reading the same known run. It never repeats the audit POST or restarts model/MCP work. Resetting the workspace invalidates outstanding callbacks. The backend's four-minute work limit is unchanged.

## Hosting boundary

No hosting configuration or paid plan change was made. The launcher already runs one worker with bounded audit admission. `/api/health` confirms process/configuration state; its `ready` field is not a model-authentication or capacity guarantee. Before the patch, HTTP 502 responses recovered without an application or hosting change; the cause was not established.

Render documents that its free services sleep after 15 minutes without inbound traffic, take about a minute to wake, can restart, and lose local state on restart. Application retries cannot remove those platform limits. Saved public evidence and the video remain available as fallbacks. [Render Free documentation](https://render.com/docs/free)

## Validation

The backend passes **181 tests** on each of Python 3.11 and 3.13 (nine engine tests and 172 discovered tests), including seven GitHub download regressions. Dependency checks and fresh static exports pass. All **34 frontend behavior tests**, JavaScript syntax, and whitespace checks pass. A fresh static export includes the final frontend. [Offline verification](evidence/reliability-patch-offline.json). Both [Linux CI jobs passed](https://github.com/Raghuvansyn/datasetfit/actions/runs/53106317752) for runtime `d284fd36a4c57bbefef835b2d0756d72dc4b58b8`.

## Deployed acceptance — January 1

Render reported that runtime live, and its public JavaScript matched the released file. A [fresh HTTPS audit](evidence/reliability-patch-live-verification.json) used the original open-ended penguin question without a supplied download URL and completed with verified Exa and Firecrawl HTTP 200 receipts. It used seven model requests, seven MCP calls, one bounded sample fetch, and 41,769 provider-reported tokens. Costs and Produck credits remain unknown. The sample contained 200 rows/eight columns, with 199 finite values in each requested measurement column; fit remained partial. [Run JSON](evidence/reliability-patch-live-run.json) · [Report](evidence/reliability-patch-live-report.md).

The planner selected an already-raw `raw.githubusercontent.com` URL. Consequently, **this deployed run did not exercise the GitHub preview normalizer**. The separate local public-HTTP regression above tested the exact previously failed preview. Both preserve the original question and have separate evidence; neither proves reliability across arbitrary questions.

The [downloaded loader](evidence/reliability-patch-live-loader.py) matched the current generator and retained the original brief. Its [independent execution](evidence/reliability-patch-loader-verification.json) reproduced 200 rows/eight columns, the first preview row, `NA` markers, and 199 finite values in each requested measurement column. The download used the owner's HTTPS API session, not a browser click. An independent client received 404 for the run JSON, report, and loader.

The [hosted smoke check](evidence/reliability-patch-hosted-smoke.json) passed health, a synthetic audit, report/loader downloads, session isolation, and public captured-audit access with zero model/MCP calls. The [deployed browser check](evidence/reliability-patch-browser.json) confirmed that a healthy connection retry preserved draft input and reset cleared it, with no page overflow at 390 pixels. Transient-failure injection and cancellation are covered by offline tests; no new live failure was manufactured to claim recovery.

The [hosting observation record](evidence/reliability-patch-hosting.json) separates short health probes from deployment and provider acceptance. All **18 pre-deployment** and **12 post-deployment** probes returned HTTP 200 with `ready: true`. The post-deployment health requests had a median response time of **0.195 seconds** and maximum of **3.535 seconds**. These are bounded health observations, not audit latency, a forced cold-start test, or an uptime guarantee. Free-host cold starts, restarts, ephemeral state, and provider capacity remain limits.
