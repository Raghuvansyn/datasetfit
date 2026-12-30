# Frozen release: final reliability check

Feature scope is frozen. This pass made documentation and presentation changes only. The deployed runtime remains `632e4852a6e37b667da2e6c8ddb76cbad1680586`; later source commits preserve that runtime.

## Verified in this final pass

- **174 backend tests** passed on each of Python 3.11.15 and 3.13.0: nine engine tests and 165 discovered tests.
- **25 frontend tests**, JavaScript syntax, dependency checks, whitespace checks, and the four-run static export passed. [Exact offline record](evidence/freeze-offline-check.json).
- GitHub's [source/evidence checks](https://github.com/Raghuvansyn/datasetfit/actions/runs/52850192338) completed successfully on Python 3.11 and 3.13. This link records the checked commit; newer documentation commits have their own runs.
- The deployed health endpoint returned HTTP 200 with live mode configured. A new **synthetic** audit completed, made zero model/MCP calls, and returned its report and loader. The same run, report, and loader returned HTTP 404 to an independent client. All three public captured audits remained readable. [Current hosted check](evidence/freeze-hosted-check.json).
- The public interface accepted free-text input. **Start a new audit** cleared the example and hid the previous results. Desktop width 1280 and mobile width 390 had no horizontal page overflow; the live action remained enabled. This was browser emulation, not physical-device testing.
- The stale readiness document's older test counts and static-only hosting description were corrected.

## Actual model and Produck execution

The final pass above does not claim another fresh provider run. The [latest deployed live acceptance](evidence/hosted-release-verification.json) separately records a completed penguin audit with seven model requests, seven MCP calls, one public sample fetch, and matching Exa/Firecrawl HTTP 200 receipts. It inspected 200 rows and eight columns. Each requested measurement had 199 finite values; sample fit remained partial.

The acceptance reported 43,556 model tokens. The downloaded loader matched the independently executed loader byte for byte. Earlier failures remain in the evidence ledger. The final successful live run needed no retry; final-response 5xx recovery is covered by mocked regression tests, not represented as a demonstrated live recovery.

## Presentation and limits

Use the [spoken pitch](PITCH.md), [walkthrough script](DEMO_SCRIPT.md), and [judging guide](JUDGING_GUIDE.md). Captured audit scenes must stay labeled as historical evidence. The useful claim is an evidence-backed next decision, not complete dataset certification.

Free-host cold starts, provider failures, quota limits, and ephemeral session storage remain operational limits. Health confirms configuration, not current model authentication or guaranteed capacity. Sample checks do not establish complete coverage, units, semantics, licensing, individual uniqueness, or causal validity. No sustained load test or physical-mobile-device review is claimed.

The public repository and write-up are prepared. Event submission and the organizer's final deadline/form remain separate from this readiness check.

A 112-second narrated walkthrough and captions are prepared as separate submission media. [Media verification](evidence/demo-video-verification.json) records the final MP4 checksum, format, and review limits.
