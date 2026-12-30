# DatasetFit — 60-second judge pitch

## Spoken pitch

DatasetFit helps analysts answer a question before they build: can this dataset support the analysis I actually need?

It turns the question into a visible research contract, discovers tools through Produck’s MCP router, checks source documentation, and inspects a bounded data sample.

Here’s the key example: Gapminder has the requested columns, but its documented five-year observations cannot support a daily analysis. DatasetFit makes that mismatch visible. Its “What can I do instead?” advice shows the evidence and explicitly labels any suggestion that changes the question.

Our latest deployed penguin audit verified Exa and Firecrawl execution, inspected 200 rows across eight columns, and flagged incomplete numeric measurements. It returned a partial assessment, with a report and reproducible loader.

The value is an earlier, better decision: proceed, investigate, or revise the question—with evidence for why.

## Delivery notes

- Target about 60 seconds; speak naturally and pause after the Gapminder example.
- Show the Gapminder captured audit while explaining the mismatch. Keep its **Captured audit replay** label visible.
- Show the final penguin report for the 200-row result. Say “latest deployed audit,” not “running now,” when presenting saved evidence.
- If asked what is creative: **the agent checks whether the data fits the intended analysis, then proposes evidence-based next steps without silently changing the brief.**
- If asked whether it guarantees suitability: **No. It reports bounded sample observations, source claims, and remaining unknowns separately.**

## Evidence behind the pitch

- [Gapminder daily-resolution audit](evidence/gapminder-daily-limits-report.md): requested daily analysis; documented five-year observations; scope-preserving and explicitly scope-changing advice.
- [Final deployed penguin report](evidence/hosted-release-report.md): 200 rows, eight columns; 199 of 200 values in each requested measurement were finite numeric values; final sample fit **partial**.
- [Final deployed verification](evidence/hosted-release-verification.json): completed fresh HTTPS audit on runtime `632e485`; matching Exa and Firecrawl HTTP 200 receipts; seven model requests and seven MCP calls.
- [Source repository](https://github.com/Raghuvansyn/datasetfit) · [Live application](https://datasetfit-live.onrender.com) · [Captured audit gallery](https://datasetfit-research-lab.snappybunch128.chatgpt.site)

The recorded sample does not establish full-dataset coverage, semantic correctness, or licensing. The pitch makes no claim of market uniqueness or a guaranteed competition outcome.
