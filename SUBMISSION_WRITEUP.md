# DatasetFit — evidence before analysis

A dataset can have the right title and columns while being unable to support the intended analysis. DatasetFit helps analysts discover that mismatch before investing in a notebook, dashboard, or predictive model.

The user supplies a question, geography, dates, optional fields, and time resolution. Before searching, the agent interprets the brief into concepts, tentative column aliases, expected types, and assumptions. The original request remains intact and the interpretation is visible for review. AI-generated mappings are hypotheses, not proof of meaning.

Produck is central to the workflow. The application loads the hosted MCP router's actual tools, discovers routes, and executes them through Produck. Python verifies metadata, constructs controlled calls, enforces budgets, and checks matching provider receipts. A model's claim of success is insufficient.

Captured Codex-backed audits show distinct outcomes. Bike demand has 200 inspected daily rows and all five requested fields. Gapminder has matching columns, but documented five-year observations cannot support daily analysis; its audit preserves a real Firecrawl 502 and recovery. A Delhi PM2.5 attempt verifies Exa and Firecrawl but cannot fetch the CSV. Later local download checks succeed, yet their Ahmedabad 2015 prefix leaves Delhi 2019 coverage and monthly counts unknown. The original partial attempt remains intact. A separate Iris audit verifies both services, inspects 150 rows, and exports a loader that reproduces the saved sample.

“What can I do instead?” turns recorded checks into deterministic next-step advice. Each suggestion identifies a blocker, action, evidence, and whether it changes the question. Advice preserves source restrictions and never silently revises the brief or executes a repair.

Results include sample rows, sources, assumptions, execution history, measured tokens, reports, and Python loaders. Loaders share the bounded parser, retain the original brief, and detect missing previously observed columns. The [public judge demo](https://datasetfit-research-lab.snappybunch128.chatgpt.site) offers captured evidence and a fixed synthetic sample without setup. It cannot execute fresh questions.

A hosted runtime now implements browser-session ownership, quotas, retention, cold-start retry, and a live-pause switch. **It is not deployed.** Gemini 3.5 Flash Lite smoke tests pass. One subsequent API audit verified Exa and inspected 150 rows, but malformed question interpretation left relevance unknown; public acceptance is still in progress. Fresh hosted audits remain paused; the prepared Render Free configuration is not a live-service claim. [Hosted status](HOSTED_DEPLOYMENT.md).

The current code passes 162 backend tests on Python 3.11 and 3.13, 25 frontend tests, syntax checks, and export regressions. Historical local Codex evidence remains valid. Sample checks cannot establish complete coverage, semantic equivalence, licensing, or causality. DatasetFit helps an analyst identify what the evidence supports and what remains unknown.

[Judging guide](JUDGING_GUIDE.md) · [Live evidence and limitations](VALIDATION.md)
