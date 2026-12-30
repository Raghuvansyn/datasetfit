# DatasetFit — evidence before analysis

A dataset can have the right title and columns while being unable to support the intended analysis. DatasetFit helps analysts discover that mismatch before investing in a notebook, dashboard, or predictive model.

The user supplies a question, geography, dates, optional fields, and time resolution. Before searching, the agent interprets the brief into essential concepts, tentative column aliases, expected types, and assumptions. The original request remains intact, with the interpretation visible for review.

Produck is central to the workflow. The application loads the hosted MCP router's actual tool descriptions, discovers services and routes, and executes them through Produck. Python verifies route metadata, constructs controlled calls, enforces budgets, and validates matching provider receipts. A model's claim of success is insufficient.

Captured autonomous audits show distinct outcomes. Bike demand has 200 inspected daily rows and all five requested fields. Gapminder has matching columns but documented five-year observations cannot support daily analysis; its audit preserves a real Firecrawl 502 and recovery. A team-selected, previously untested Delhi PM2.5 question verifies Exa and Firecrawl but its first CSV download fails. Later local download checks succeed; the saved preview shows Ahmedabad in 2015, leaving requested Delhi 2019 coverage and monthly counts unknown. The original partial run remains intact; rechecks are not new agent/MCP runs or external user feedback.

“What can I do instead?” turns recorded checks into deterministic next-step advice. Each suggestion identifies a blocker, an action, supporting evidence, and whether it would change the question. Suggestions preserve source restrictions and never silently revise the brief or execute a repair. The analyst retains the decision about what to investigate or change.

A fresh Iris question independently re-verified the local live workflow: Produck routed Exa and Firecrawl, DatasetFit inspected 150 rows, and its exported loader reproduced the saved sample and returned all three species. The audit preserved a duplicate-row finding instead of presenting unchecked suitability as certain.

Results include sample rows, source references, unresolved assumptions, execution history, token usage, and downloadable reports and Python loaders. Loaders share the bounded parser, retain the original brief, and detect missing previously observed columns. The [public judge demo](https://datasetfit-research-lab.snappybunch128.chatgpt.site) makes these captured audits and the synthetic sample available without installation or credentials. It does not execute fresh questions; replay is not a fresh live run, and the separate fixture demo is synthetic.

The current version passes 105 backend tests on Python 3.11 and 3.13 locally, plus nineteen frontend behavior tests. The verified local planner uses a supported Codex login; a separate API adapter is unverified. DatasetFit is a local prototype: 200 sampled rows cannot establish complete coverage, meaning, licensing, or causality. Its output helps an analyst decide what the evidence supports and what remains unknown.

[Judging guide](JUDGING_GUIDE.md) · [Live evidence and limitations](VALIDATION.md)
