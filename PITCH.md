# DatasetFit — 60-second judge pitch

## Spoken pitch

DatasetFit helps analysts answer a question before they build: can this dataset support the analysis I actually need?

It preserves the original brief, records reviewable requirements, discovers services through Produck's MCP router, and checks a bounded public-data sample. The report keeps source claims, observed values, and unknowns separate.

Here is the useful counterexample: in our recorded Gapminder audit, the requested columns exist, but documented five-year observations cannot support a daily question. DatasetFit shows why. Its “What can I do instead?” advice cites the evidence and explicitly marks any suggestion that changes the question.

The output is a report, an eligible reproducible loader, and a concrete next decision: proceed, investigate a gap, or revise the question deliberately. It gives analysts evidence before they invest in analysis.

## Delivery notes and current evidence

- Target about 60 seconds; keep the **Captured audit replay** label visible when showing the December 30 Gapminder result. Never call a replay a live execution.
- Runtime `d6e9d3` is confirmed live. [CI passed](https://github.com/Raghuvansyn/datasetfit/actions/runs/53119905645): 215 backend tests on each Python version and 34 frontend tests.
- Fresh public penguin and Gapminder audits completed through Exa and Firecrawl. Both inspected 200 rows, retained partial fit, and produced loaders that independently reproduced the samples. [Penguin report](evidence/final-hosted-penguins-report.md) · [Loader check](evidence/final-hosted-penguins-loader.json) · [Fresh Gapminder check](evidence/final-hosted-gapminder.json).
- Mobile form/results and reset behavior passed; the public video loaded and its evidence labels/captions were reviewed. Audio was not independently listened to. [Browser](evidence/final-release-browser.json) · [Video](evidence/final-release-video.json) · [Final readiness](FINAL_READINESS.md).

Historical support: [Gapminder report, December 30, 2026 UTC](evidence/gapminder-daily-limits-report.md); [earlier hosted penguins, January 1 on d284fd3](evidence/reliability-patch-live-verification.json). Keep those dates and scopes explicit.

If asked what is creative: the agent checks whether the data fits the intended analysis and turns demonstrated gaps into specific next steps without silently changing the goal. If asked about guarantees: bounded samples do not certify complete coverage, semantic correctness, or licensing. No market-uniqueness or competition-outcome claim is needed.
