# Final submission readiness — January 1, 2027

The runtime `d6e9d3a4d00c796f3ba3223b8461b0e72e0cf3ef` is live on the existing Render Free service. Features and hosting configuration remain frozen. Submission readiness is based on the checks below, not a promise of error-free operation or uninterrupted upstream availability.

## Release checks

- [Runtime CI](https://github.com/Raghuvansyn/datasetfit/actions/runs/53119905645): both Linux jobs passed. Local Python 3.11 and 3.13 checks each passed **215 backend tests**; **34 frontend tests**, dependency checks, syntax checks and static export also passed. [Offline evidence](evidence/policy-recovery-offline.json).
- [Fresh penguin audit](evidence/final-hosted-penguins.json): original open-ended question, no supplied download URL; completed via verified Exa and Firecrawl HTTP 200 receipts. Inspected **200 rows/eight columns**, with **199 finite values** per requested numeric measurement. Fit remained **partial**. Six model requests, six MCP calls, one sample fetch, **35,194 provider-reported tokens**.
- [Penguin report](evidence/final-hosted-penguins-report.md) and [downloaded loader](evidence/final-hosted-penguins-loader.json): owner-session HTTPS downloads succeeded. Independent execution matched the generator, original brief, first row, `NA` markers and numeric counts. Unrelated sessions received 404 for JSON, report and loader.
- [Fresh Gapminder audit](evidence/final-hosted-gapminder.json): completed with verified Exa/Firecrawl use; **200 rows/six columns** and all explicit fields present, but year-precision observations did not establish requested daily coverage. The original no-interpolation/source restriction remained intact. Advice preserves the question or explicitly marks a proposed change. [Report](evidence/final-hosted-gapminder-report.md) · [Loader reproduction](evidence/final-hosted-gapminder-loader.json).
- Gapminder recovered from one real temporary model-server error within seven total model requests and six MCP calls. **42,792 tokens were reported by successful responses; exact total usage remains unknown**, including the failed response. This is one observed recovery, not a guarantee that every provider failure recovers.
- [Hosted smoke checks](evidence/final-release-smoke.json): health 200, synthetic sample completed with zero provider calls, report/loader endpoints 200 for owner and 404 for independent clients, secure HttpOnly ownership, and all three captured audits accessible.
- [Browser review](evidence/final-release-browser.json): sample results, next-step advice, mobile layout and clearing a new audit checked. Download methods and any browser-tool limitations are recorded precisely.
- [Video review](evidence/final-release-video.json): public page/media loaded, duration 112 seconds, correct links, readable captions, recorded-audit labels and corrected 199/200 count. Audio was not independently listened to by the reviewing model.

## Requirement mapping and pitch

| Requirement from organizer instructions / live form | Evidence |
| --- | --- |
| Build a useful agent; open innovation allowed | DatasetFit audits whether available data supports a research brief before analysis; concrete passing/partial/mismatch examples. |
| Use Produck; hosted MCP sufficient, CLI plugin optional | Actual router startup, catalog discovery, independent route metadata checks and execution receipts in both fresh audits. |
| Public GitHub repository | `Raghuvansyn/datasetfit` visibility verified public through GitHub. |
| Short write-up explaining the product and Produck use | [Submission write-up](SUBMISSION_WRITEUP.md), 209 words, plus [60-second pitch](PITCH.md). |
| Team and contact details | Solo entry and user-supplied contact details prepared in the submission form; private contact is excluded from the repository. |
| Optional video and live demo | [Video](https://datasetfit-research-lab.snappybunch128.chatgpt.site/demo/) and [live application](https://datasetfit-live.onrender.com) are linked in README and write-up. |

The creative element is the connection between the research question, evidence, and next action: interpretation precedes discovery; matching columns do not hide a resolution mismatch; advice preserves the goal or clearly identifies a changed question. The practical output is an auditable report and loader, with unknowns retained. These are demonstrated capabilities, not a claim of market uniqueness or guaranteed competition success.

## Preserved failures and limits

[Planner reliability history](PLANNER_RELIABILITY.md) retains failed preflight attempts and separates hosted observations from local diagnostics. The repair makes catalog choices consistent with the existing route policy and provides actionable, curated rejection feedback. The policy, URL protections and request budgets remain enforced.

The free host can sleep or restart; temporary runs and counters can disappear. Model/Produck capacity and public-source availability can fail. Each audit is limited to eight model requests, twelve MCP calls and four minutes. The service permits three accepted attempts per session/day, five per IP/day, twenty globally/day and one active audit. Use public information only. These process-local controls are not a durable spending cap.

A 200-row sample cannot certify whole-dataset coverage, column meaning, units, licensing, primary-key uniqueness or causal validity. Model-inferred aliases and source claims remain assumptions until checked. No automatic cleaning, interpolation, substitution or question change is performed. Token totals are provider-reported when available; costs and Produck credits remain unmeasured.

The live form displays a January 1, 2027 **8:00 PM IST deadline**. The user explicitly authorized submission before that deadline once verification passed, resolving the earlier announcement's conflicting wording. Submission confirmation is recorded separately after the final action.
