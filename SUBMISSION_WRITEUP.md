# DatasetFit — evidence before analysis

A dataset can have the right title and column names while being unable to support the analysis someone wants. DatasetFit helps researchers and analysts discover that mismatch before they invest in a notebook, dashboard, or predictive model. It produces a reviewable audit of the evidence a public dataset actually offers.

The user supplies a question, geography, dates, optional fields, and time resolution. Before searching, the agent interprets the brief into essential concepts, tentative column aliases, expected value types, and assumptions. The original request remains intact, and the interpretation is visible for review. This prevents requirements from quietly shifting to match the first convenient result.

Produck is central to the agent's workflow. The application loads the hosted MCP router's actual tool descriptions, discovers relevant services and routes, and executes them through Produck. Python verifies route metadata, constructs controlled calls, enforces budgets, and validates matching provider receipts. The planner cannot establish successful integration by merely claiming that a tool worked.

Two saved autonomous audits show why this matters. A daily bike-demand question finds UCI Bike Sharing data, verifies Exa and Firecrawl, and inspects 200 daily rows with all five requested fields. A daily Gapminder question also finds the requested columns, but source documentation describes five-year observations that cannot support the requested daily analysis. During that audit, Firecrawl returned HTTP 502; the agent recovered within its budget, preserving both failure and success receipts.

Results include source references, sample rows, deterministic checks, unresolved assumptions, a readable execution trail, token usage, and downloadable reports and Python loaders. Loaders share the app's bounded parser, retain the original brief, and detect missing previously observed columns. Judges can replay both real audits without credentials; the separate fixture demo is explicitly synthetic.

The project has 83 passing backend tests plus frontend syntax and browser validation. The verified local planner uses a supported Codex login; a separate model API adapter is implemented but unverified. DatasetFit remains a local prototype, and inspecting 200 rows cannot establish complete coverage, semantic meaning, licensing, or causality. Its useful output is a reproducible basis for deciding what the evidence supports—and what still needs investigation.

[Judging guide](JUDGING_GUIDE.md) · [Live evidence and limitations](VALIDATION.md)
