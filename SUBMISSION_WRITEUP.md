# DatasetFit — evidence before analysis

[Live app](https://datasetfit-live.onrender.com) · [Source repository](https://github.com/Raghuvansyn/datasetfit) · [Narrated demo](https://datasetfit-research-lab.snappybunch128.chatgpt.site/demo/)

DatasetFit helps analysts check whether a public dataset supports their question before investing in analysis. It preserves the original brief, proposes reviewable requirements before searching, and returns source evidence, bounded sample checks, concrete gaps, a report, and a reproducible Python loader.

Produck's hosted MCP router powers service discovery and execution. DatasetFit loads the actual tools, discovers routes, independently verifies metadata, and records matching provider receipts.

Our useful counterexample is Gapminder: having the requested columns cannot make five-year observations support daily analysis. “What can I do instead?” turns the mismatch into evidence-linked advice, explicitly marking proposals that change the question. It never silently rewrites the brief or executes repairs.

Two fresh public audits on the final release completed with verified Exa and Firecrawl calls. The penguin audit inspected 200 rows/eight columns and found 199 finite values per requested measurement. The Gapminder audit retained the daily-coverage limitation. Both returned partial assessments; independently executed downloaded loaders reproduced their samples. A temporary model error recovered within the existing request budget.

The release passes 215 backend tests on each of Python 3.11 and 3.13, plus 34 frontend tests. Judges can try it without setup. Free-host delays and sample-based limitations remain explicit; earlier failures are retained. DatasetFit makes the next analytical decision concrete and inspectable.

[Final readiness](FINAL_READINESS.md) · [Penguin audit](evidence/final-hosted-penguins.json) · [Gapminder audit](evidence/final-hosted-gapminder.json) · [Passing runtime CI](https://github.com/Raghuvansyn/datasetfit/actions/runs/53119905645)
