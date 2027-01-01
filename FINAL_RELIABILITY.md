# Frozen release: final reliability check

Current January 1 release verification: [Final readiness](FINAL_READINESS.md). The dated checkpoints below remain historical evidence.
Feature scope is frozen. The January 1 scoped reliability correction is published and deployed as `d284fd36a4c57bbefef835b2d0756d72dc4b58b8`, with passing CI and fresh hosted acceptance. The original freeze pass against runtime `632e4852a6e37b667da2e6c8ddb76cbad1680586` remains a separate historical checkpoint below.

## January 1 scoped reliability patch

A fresh open-ended audit returned a GitHub HTML preview instead of data. The backend now requests the raw view of the same eligible CSV/JSON file, retains the original URL as evidence, and exports a loader using the same requested download URL. It does not search for a replacement dataset or add sample-fetch attempts. A real public-download recheck inspected 200 rows/eight columns and its exported loader reproduced the sample, including `NA` markers; no model or MCP calls were made for that recheck.

The updated backend passes **181 tests** on each of Python 3.11 and 3.13, with dependency and static-export checks passing. All **34 frontend behavior tests**, syntax checks, and [both Linux CI jobs](https://github.com/Raghuvansyn/datasetfit/actions/runs/53106317752) pass. Render reported the deployment live, and the public JavaScript matched the released source.

A [fresh deployed audit](evidence/reliability-patch-live-verification.json) completed using the original open-ended question with no supplied source URL: seven model requests, seven MCP calls, one sample fetch, and 41,769 provider-reported tokens. Exa and Firecrawl returned verified HTTP 200 receipts. The sample contained 200 rows/eight columns, with 199 finite values in each requested measurement column; fit remained partial. The planner selected an already-raw URL, so this run did **not** exercise preview normalization. The separate exact-preview public-download regression above covers that path.

The [owner-session downloaded loader](evidence/reliability-patch-loader-verification.json) matched the current generator, preserved the original brief, and independently reproduced the first preview row, `NA` markers, and numeric counts. This download used an HTTPS API client, not a browser click. An independent client received 404 for the run, report, and loader. The [hosted smoke check](evidence/reliability-patch-hosted-smoke.json) also passed for health, synthetic audit, downloads, ownership, and public captures without model/MCP calls. The [deployed browser check](evidence/reliability-patch-browser.json) confirmed that a healthy connection retry preserved the draft, reset cleared it, and the 390-pixel layout did not overflow; injected transient failures are covered offline.

The [scoped patch record](RELIABILITY_PATCH.md) keeps these checks, original failures, and source-guided follow-up separate. Automatic source discovery is not claimed reliable across arbitrary questions, and short health observations do not establish continuous availability.

## Verified in the original freeze pass

- **174 backend tests** passed on each of Python 3.11.15 and 3.13.0: nine engine tests and 165 discovered tests.
- **25 frontend tests**, JavaScript syntax, dependency checks, whitespace checks, and the four-run static export passed. [Exact offline record](evidence/freeze-offline-check.json).
- GitHub's [source/evidence checks](https://github.com/Raghuvansyn/datasetfit/actions/runs/52850192338) completed successfully on Python 3.11 and 3.13. This link records the checked commit; newer documentation commits have their own runs.
- The deployed health endpoint returned HTTP 200 with live mode configured. A new **synthetic** audit completed, made zero model/MCP calls, and returned its report and loader. The same run, report, and loader returned HTTP 404 to an independent client. All three public captured audits remained readable. [Original hosted freeze check](evidence/freeze-hosted-check.json).
- The public interface accepted free-text input. **Start a new audit** cleared the example and hid the previous results. Desktop width 1280 and mobile width 390 had no horizontal page overflow; the live action remained enabled. This was browser emulation, not physical-device testing.
- The stale readiness document's older test counts and static-only hosting description were corrected.

## Actual model and Produck execution

The original freeze pass above did not claim another fresh provider run. The [December 31 deployed live acceptance](evidence/hosted-release-verification.json) separately records a completed penguin audit with seven model requests, seven MCP calls, one public sample fetch, and matching Exa/Firecrawl HTTP 200 receipts. It inspected 200 rows and eight columns. Each requested measurement had 199 finite values; sample fit remained partial.

The acceptance reported 43,556 model tokens. The downloaded loader matched the independently executed loader byte for byte. Earlier failures remain in the evidence ledger. The final successful live run needed no retry; final-response 5xx recovery is covered by mocked regression tests, not represented as a demonstrated live recovery.

## Presentation and limits

Use the [spoken pitch](PITCH.md), [walkthrough script](DEMO_SCRIPT.md), and [judging guide](JUDGING_GUIDE.md). Captured audit scenes must stay labeled as historical evidence. The useful claim is an evidence-backed next decision, not complete dataset certification.

Free-host cold starts, provider failures, quota limits, and ephemeral session storage remain operational limits. Health confirms configuration, not current model authentication or guaranteed capacity. Sample checks do not establish complete coverage, units, semantics, licensing, individual uniqueness, or causal validity. No sustained load test or physical-mobile-device review is claimed.

The public repository and write-up are prepared, and the [submission form is open](https://agentic.tryproduck.com/hackathon/quack/submit). Its visible deadline is **January 1, 2027, 8:00 PM IST**, while the announcement says to submit after the hackathon ends at 8:00 PM. That conflict still needs organizer clarification; this check does not assume a later deadline. Team and leader details, and actual submission, remain separate from technical readiness.

A 112-second narrated walkthrough and captions are prepared as separate submission media. [Media verification](evidence/demo-video-verification.json) records the final MP4 checksum, format, and review limits.
