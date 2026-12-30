# Judge DatasetFit in two minutes

Start the app using the [README's credential-free instructions](README.md#run-without-credentials), then open [localhost:8765](http://127.0.0.1:8765). No model account or Produck key is needed to review the bundled evidence. The **Evidence lab** replays captured live audits; opening a replay makes no new model or provider calls.

| Time | Action | What to inspect |
| --- | --- | --- |
| 0:00–0:30 | Open **A useful reason to stop**: [daily Gapminder audit](http://127.0.0.1:8765/?run=449a9b1b38024e25ab15b0aac87e6de6#results). | The original question asks for daily analysis. The interpretation was recorded before discovery. The requested columns exist, but source documentation describes five-year observations. Matching column names are insufficient. |
| 0:30–1:00 | Inspect the sample checks and execution trail. | Year-level observations cannot establish daily coverage. Nonoverlap in a bounded sample stays unknown. Exa and Firecrawl have verified successful receipts; the trail also retains a real Firecrawl 502 followed by a successful retry. |
| 1:00–1:30 | Return to the Evidence lab and open **A sample worth investigating**: [daily bike demand](http://127.0.0.1:8765/?run=a323adc79cc949be8bf87c51a3b569a8#results). | The five requested fields and 200 daily sample rows are visible. The report still flags what requires review: scaled measurements, mirror provenance, complete coverage, and modeling assumptions. |
| 1:30–2:00 | Download a report and Python loader; inspect usage. | Artifacts preserve the original brief and assumptions. The loader shares the bounded parser and checks previously observed columns. Missing token totals stay unknown rather than becoming zero. |

The replay banner says **Captured audit replay**. This is preserved evidence from an actual run, not a fresh execution. Downloading an artifact is local. Running a live loader fetches its public dataset again, without using a model or Produck key; it returns a bounded sample rather than the entire dataset.

## Evidence behind the interface

- [Bike demand report](evidence/bike-demand-recheck-report.md) and [captured run JSON](evidence/run-a323adc79cc949be8bf87c51a3b569a8.json).
- [Gapminder mismatch report](evidence/gapminder-daily-limits-report.md) and [captured run JSON](evidence/run-449a9b1b38024e25ab15b0aac87e6de6.json).
- [Loader verification](evidence/readiness-loader-verification.json), [validation record](VALIDATION.md), and [offline regression tests](tests/).
- [Controlled route policy](route_policy.py): Python verifies discovered routes and constructs the allowed execution calls.

The synthetic fixture demo is separate and explicitly labeled. Use it to exercise the interface without credentials; do not count it as live integration evidence.

DatasetFit assesses evidence from a bounded sample. It does not certify whole-dataset fitness, licensing, or causal validity. New live audits are optional and require the credentials described in the [README](README.md#configure-a-new-live-audit).
