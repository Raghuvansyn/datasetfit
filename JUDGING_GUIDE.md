# Judge DatasetFit in two minutes

Open the [public DatasetFit demo](https://datasetfit-research-lab.snappybunch128.chatgpt.site). No installation, account, or API key is needed. The **Evidence lab** replays captured live audits; opening a replay makes no new model or provider calls. The public build does not execute new research questions. To run the Python application locally, use the [README's credential-free instructions](README.md#run-without-credentials).

| Time | Action | What to inspect |
| --- | --- | --- |
| 0:00–0:25 | Open **A useful reason to stop**: [daily Gapminder audit](https://datasetfit-research-lab.snappybunch128.chatgpt.site/?run=449a9b1b38024e25ab15b0aac87e6de6#results). | The original question asks for daily analysis. Its interpretation predates discovery. Requested columns exist, but documented five-year observations cannot support daily analysis. |
| 0:25–0:50 | Inspect **What can I do instead?** and the execution trail. | Advice cites recorded checks. A proposed change of question is labeled and has not been executed. Verified Exa/Firecrawl receipts and a real 502 followed by successful recovery remain visible. |
| 0:50–1:15 | Open **A sample worth investigating**: [daily bike demand](https://datasetfit-research-lab.snappybunch128.chatgpt.site/?run=a323adc79cc949be8bf87c51a3b569a8#results). | All five requested fields and 200 daily sample rows are present. Scaled measurements, provenance, and complete coverage still need review. |
| 1:15–1:45 | Open **Delhi air quality**: [first live attempt](https://datasetfit-research-lab.snappybunch128.chatgpt.site/?run=cd11d3da3d4444a2a9478a4ae0505288#results). | This previously untested brief finished partial: providers executed, but the CSV fetch failed and zero rows were inspected. Delhi coverage and monthly counts remain unknown. Advice recommends investigation; it does not manufacture counts. |
| 1:45–2:00 | Download the bike report and loader; inspect usage. | The artifacts retain the original brief. The loader shares the bounded parser and checks previously observed columns. Incomplete token totals stay unknown. |

The replay banner says **Captured audit replay**. This is preserved evidence from an actual run, not a fresh execution. Downloading retrieves the existing artifact. Running a live loader fetches its public dataset again, without using a model or Produck key; it returns a bounded sample rather than the entire dataset.

Next-step suggestions are deterministic advice from the candidate's recorded checks. Historical replays compute this advice on response/report copies without changing saved snapshots. The bundled Markdown reports were regenerated with current advice; original run JSON remains unchanged. Displaying advice does not trigger new research, repair data, or silently alter the original brief. Goal-preserving advice retains permitted-source restrictions. A sample that does not cover the requested period remains incomplete evidence about the full dataset, not proof that the period is absent.

## Evidence behind the interface

- [Bike demand report](evidence/bike-demand-recheck-report.md) and [captured run JSON](evidence/run-a323adc79cc949be8bf87c51a3b569a8.json).
- [Gapminder mismatch report](evidence/gapminder-daily-limits-report.md) and [captured run JSON](evidence/run-449a9b1b38024e25ab15b0aac87e6de6.json).
- [Delhi first-attempt report](evidence/delhi-air-quality-report.md), [captured run JSON](evidence/run-cd11d3da3d4444a2a9478a4ae0505288.json), and [brief frozen before discovery](evidence/delhi-air-quality-brief.json). This is a team-selected test, not external user feedback.
- [Separate local Delhi download recheck](evidence/delhi-download-recheck.json): later downloads succeeded and 200 rows were inspected; the saved preview shows Ahmedabad in 2015. It does not verify Delhi 2019 coverage or monthly counts. The local recheck used no model/MCP calls and did not replace the original partial run.
- [Loader verification](evidence/readiness-loader-verification.json), [validation record](VALIDATION.md), and [offline regression tests](tests/).
- [Controlled route policy](route_policy.py): Python verifies discovered routes and constructs the allowed execution calls.

The synthetic fixture demo is separate and explicitly labeled. Use it to exercise the interface without credentials; do not count it as live integration evidence.

DatasetFit assesses evidence from a bounded sample. It does not certify whole-dataset fitness, licensing, or causal validity. New live audits are optional and require the credentials described in the [README](README.md#configure-a-new-live-audit).
