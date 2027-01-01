# Judge DatasetFit in two minutes, then try a fresh question

[Open the live app](https://datasetfit-live.onrender.com) · [Watch the narrated demo](https://datasetfit-research-lab.snappybunch128.chatgpt.site/demo/) · [Static captured-audit fallback](https://datasetfit-research-lab.snappybunch128.chatgpt.site)

Runtime `d6e9d3` is confirmed live with [passing CI](https://github.com/Raghuvansyn/datasetfit/actions/runs/53119905645): **215 backend tests on each of Python 3.11/3.13 and 34 frontend tests**. **Two fresh public audits and their independently executed loaders passed.** The historical tour below remains separately labeled recorded evidence. [Final readiness](FINAL_READINESS.md).

| Time | Action | What to inspect |
| --- | --- | --- |
| 0:00–0:35 | Open the captured [daily Gapminder audit](https://datasetfit-research-lab.snappybunch128.chatgpt.site/?run=449a9b1b38024e25ab15b0aac87e6de6#results), December 30, 2026 UTC. | The question contract precedes discovery. Requested columns exist, but documented five-year observations cannot support daily analysis. |
| 0:35–1:00 | Inspect **What can I do instead?** and the execution trail. | Advice cites recorded checks, respects source restrictions, and flags proposed changes to the question. Exa/Firecrawl receipts retain a real failure and recovery. Suggestions are not executed repairs. |
| 1:00–1:30 | Open captured [Bike Sharing](https://datasetfit-research-lab.snappybunch128.chatgpt.site/?run=a323adc79cc949be8bf87c51a3b569a8#results), December 30, 2026 UTC. | All five explicit fields and 200 daily sample rows were inspected. Download the report and eligible loader; complete coverage and meaning remain unverified. |
| 1:30–2:00 | Open the captured [Delhi first attempt](https://datasetfit-research-lab.snappybunch128.chatgpt.site/?run=cd11d3da3d4444a2a9478a4ae0505288#results), December 30, 2026 UTC. | Providers executed, but the CSV download failed: zero inspected rows, unknown coverage/counts, and no loader. Failure is retained rather than presented as a finding. |

## Current-release acceptance

| Check | Evidence to complete |
| --- | --- |
| Fresh penguin question | Completed: 200 rows/eight columns, 199 finite values per requested measurement, partial fit; verified Exa and Firecrawl; six model requests/six MCP calls, 35,194 reported tokens. [Audit](evidence/final-hosted-penguins.json) · [Report](evidence/final-hosted-penguins-report.md) |
| Downloaded loader and private ownership | Owner-session HTTPS downloads and independent loader execution reproduced 200 rows/eight columns, missing markers and numeric counts. Unrelated clients received 404 for JSON/report/loader. [Record](evidence/final-hosted-penguins-loader.json) |
| Fresh Gapminder question | Completed: 200 rows/six columns, all explicit fields present, but requested daily coverage remained partial with observed year precision. Exa and Firecrawl verified; one temporary model error recovered within seven requests/six MCP calls. Known tokens 42,792; exact total unknown. [Audit](evidence/final-hosted-gapminder.json) |
| Hosted/browser/video checks | Passed health, synthetic audit, report/loader responses, all three saved captures, secure HttpOnly ownership and unrelated-client 404 checks. 390-pixel form/results fit without horizontal overflow; sample UI completed and Start a new audit cleared the workspace. Public video loaded (112 seconds); visuals/captions reviewed. Independent audio listening was unavailable. See the scoped browser/download record. [Smoke](evidence/final-release-smoke.json) · [Browser](evidence/final-release-browser.json) · [Video](evidence/final-release-video.json) |

The [December 31 browser penguin acceptance](evidence/hosted-acceptance.json) and [January 1 d284fd3 acceptance](evidence/reliability-patch-live-verification.json) are separately dated earlier checkpoints. Current-release evidence is linked above. Model-service failures and the [earlier GitHub-preview failure](RELIABILITY_PATCH.md) remain separately documented.

## Ask your own public-data question

Choose **Start a new audit**, enter a question, and select **Run audit**. No installation, account, or visitor API key is needed. An example is: “Can I compare bill length and body mass across Palmer penguin species using one row per penguin, while checking missing measurements before analysis?” Optional explicit fields: `species, bill_length_mm, body_mass_g`.

An audit can take up to four minutes, beyond the two-minute evidence tour. A free host may wake slowly; **Retry connection** can resume a known run without resubmitting work. Review the proposed mappings, provider receipts, sample checks, advice, and measured usage. A new run is not guaranteed to match an earlier result.

Use public information only: the question reaches the model, Produck, and downstream providers. Free Gemini processing may improve Google products. Defaults allow 3 accepted attempts/session/day, 5/IP/day, 20 globally/day, and one active audit. Fresh results belong to the originating browser session for at most 24 hours; their URLs are not public sharing links. Free-host resets can erase runs and counters. Download needed artifacts promptly. [Hosting scope](HOSTED_DEPLOYMENT.md).

## What the evidence means

Captured replays and advice display make no new model/provider calls and do not alter the original brief. A downloaded live loader fetches its public source only when separately executed and returns at most 200 rows. The synthetic sample is explicitly labeled.

Completion and successful receipts do not certify full coverage, units, meaning, individual uniqueness, licensing, or causality. Unknown token costs and Produck credits remain unknown. The creative contribution is a question-specific feasibility decision with visible evidence and explicit next steps.

Hosted Produck MCP is the application's integration; the coding plugin is optional under the supplied organizer clarification. Public repository and short write-up are prepared submission artifacts; video and live URL are optional. Team/leader fields and the conflicting deadline instructions remain separate unresolved submission matters. [Write-up](SUBMISSION_WRITEUP.md) · [Validation](VALIDATION.md).
