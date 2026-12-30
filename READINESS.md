# DatasetFit readiness

DatasetFit is a working local hackathon MVP with real hosted Produck MCP execution. Its repository and write-up are prepared for submission; the event form remains pending. It is not a production service.

| Item | Current evidence |
| --- | --- |
| Open innovation | DatasetFit is our chosen problem: establish observable dataset feasibility before investing in analysis. It is not an assigned example. |
| Produck inside the agent | Real discovery and execution through the hosted MCP router, with independently matched Exa and Firecrawl receipts. The CLI plugin is optional under the latest organizer clarification. |
| Useful output | Reviewable question interpretation, inspected rows, sample checks, source links, original brief, public execution receipts, report, and bounded Python loader. Next-step advice names a blocker, an action, its evidence, and whether the proposal changes the question. Suggestions do not execute repairs or change the saved brief. |
| Testing | The current version passed 105 backend tests on both Python 3.11 and 3.13 locally, plus 19 frontend behavior tests and syntax checks. The [GitHub Actions workflow](https://github.com/Raghuvansyn/datasetfit/actions/workflows/tests.yml) runs the same checks on both Python versions and shows the latest CI status. See [validation](VALIDATION.md) for the scope and history of recorded results. |
| Browser review | New advice was visually verified in two columns at 768 pixels and one column at 390/320 pixels; its supporting-check disclosure opened at 320 pixels. A single desktop candidate uses the available width. The Delhi card opened partial results with no loader, inspectable advice, and saved usage. The new-view fixture transition was not rechecked in this browser review; Node/API tests cover it. Physical iOS/Android devices remain unverified. |
| Recovery | A real Firecrawl HTTP 502 was retained and recovered from in the Gapminder daily-resolution audit. Offline tests additionally exercise all-provider failure and exhausted call budgets. |
| Held-out question | A team-selected Delhi PM2.5 brief was frozen before discovery. The first live attempt verified Exa and Firecrawl but inspected zero rows after a download failure. Later local download checks succeeded; 200 rows were inspected and the saved preview shows Ahmedabad in 2015, leaving requested Delhi 2019 coverage/monthly counts unknown. The original partial run remains unchanged. Local rechecks are not new agent/MCP runs or external testimonials. |
| Public demo | [Open without setup](https://datasetfit-research-lab.snappybunch128.chatgpt.site). Three captured real audits, one fixed synthetic sample, and available downloads. No new model or Produck calls; arbitrary new questions do not execute online. |
| GitHub repository | [Public source repository](https://github.com/Raghuvansyn/datasetfit), with captured evidence, setup instructions, tests, and an offline CI workflow. |
| Short write-up | [Final write-up](SUBMISSION_WRITEUP.md), ready to adapt to the submission form’s fields or word limit. |
| Video | Optional according to the organizer clarification; not prepared. |
| Submission announcement | Expected around January 1 according to the user. The exact form and final submission instructions remain pending. |

Future validation can broaden coverage to unfamiliar questions and physical mobile devices. A public static demo and evidence viewer is deployed; fresh online research is not enabled. Full-dataset coverage, semantic meaning, licensing, unit correctness, and causal validity remain outside the guarantees of bounded sample checks. The exported loader rejects missing previously observed columns; it does not detect every kind of schema change.

The strongest demonstration is a contrast between supported sample checks and a plausible request the data cannot support: daily analysis from Gapminder's sparse historical observations. The execution receipts and working sample loader make the outcome inspectable rather than relying on the model's assertion.
