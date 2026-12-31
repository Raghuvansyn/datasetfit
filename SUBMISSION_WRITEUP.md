# DatasetFit — evidence before analysis

[Watch narrated demo (1:52)](https://datasetfit-research-lab.snappybunch128.chatgpt.site/demo/) · [Try the live app](https://datasetfit-live.onrender.com) · [Source repository](https://github.com/Raghuvansyn/datasetfit) · [Judging guide](JUDGING_GUIDE.md)

The demo presents actual app captures and labeled recorded audits, with narration and captions.

A dataset can have the right title and columns while being unable to support the intended analysis. DatasetFit helps analysts expose that mismatch before investing in a notebook, dashboard, or model. It is our own problem choice for Quackathon's open innovation brief.

The user supplies a question, geography, dates, optional fields, and time resolution. Before searching, the agent interprets the brief into concepts, tentative column aliases, types, and assumptions. The original request stays intact and the interpretation remains visible for review. AI mappings are hypotheses, not proof of meaning.

Produck is central: the application loads its hosted MCP router's actual tools, discovers routes dynamically, and executes them through Produck. Python verifies route metadata, constructs controlled calls, enforces budgets, and checks matching provider receipts. The coding plugin is optional; the application uses hosted MCP directly.

Judges can submit a fresh public-data question without supplying credentials. On December 31, 2026 IST, a browser-submitted Palmer penguins audit used Gemini 3.5 Flash Lite and verified Exa plus two Firecrawl executions. It inspected 200 rows/eight columns and found all three requested fields. Only 199 of 200 values were finite in each requested measurement column, so sample fit remained **partial**. The downloaded loader independently reproduced the bounded sample, including its missing-value markers. A failed first attempt before MCP execution is preserved alongside the success.

Captured audits provide useful contrasts: daily Bike Sharing observations; Gapminder's documented five-year observations against a daily question; and a Delhi air-quality attempt whose failed download left coverage unknown. “What can I do instead?” converts recorded checks into concrete, evidence-linked advice. Suggestions explicitly flag changes to the question and never silently rewrite it or execute a repair.

Results include sample values, sources, assumptions, execution history, measured tokens, reports, and Python loaders with schema-drift checks. The hosted penguins run reported 76,240 tokens; unknown costs and Produck credits remain unknown. [Acceptance evidence](evidence/hosted-acceptance.json) and [validation](VALIDATION.md) separate observed results from limitations.

Free hosting has cold starts, limited capacity, and ephemeral session-private runs. Download artifacts promptly; use only public information. A [static fallback](https://datasetfit-research-lab.snappybunch128.chatgpt.site) preserves three captured audits and a labeled synthetic sample. Sample checks cannot certify full coverage, semantic equivalence, licensing, or causality. DatasetFit makes the next analytical decision more inspectable, rather than treating discovery as proof that the data fits.
