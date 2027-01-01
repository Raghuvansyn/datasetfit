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

The backend passes 181 tests on each of Python 3.11 and 3.13 (nine engine tests and 172 discovered tests), including seven GitHub download regressions. Dependency checks and fresh static exports pass. All 34 frontend behavior tests, JavaScript syntax, and whitespace checks pass. A fresh static export includes the final frontend. [Offline verification](evidence/reliability-patch-offline.json). Deployed acceptance will be recorded after publication; the local download regression is not a deployed acceptance test.
