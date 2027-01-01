# DatasetFit — evidence before analysis

[Watch narrated demo (1:52)](https://datasetfit-research-lab.snappybunch128.chatgpt.site/demo/) · [Try the live app](https://datasetfit-live.onrender.com) · [Source repository](https://github.com/Raghuvansyn/datasetfit) · [Judging guide](JUDGING_GUIDE.md)

DatasetFit checks whether a dataset supports a research question before an analyst invests in analysis. It preserves the original brief, proposes reviewable requirements before searching, inspects bounded samples, and explains specific gaps. Our strongest counterexample is Gapminder: the requested columns exist, but its documented five-year observations cannot support daily analysis.

Produck powers the agent's discovery and execution through its hosted MCP router. The app loads the router's tools, discovers routes dynamically, constructs controlled calls, and verifies matching Exa and Firecrawl receipts. Results combine source evidence, sample values, execution history, measured usage, reports, and reproducible Python loaders. “What can I do instead?” offers evidence-linked next steps and explicitly marks proposed question changes.

Judges can ask a fresh public-data question without setup or credentials. On January 1, the deployed app completed the original open-ended penguin question with no supplied download URL: seven model requests, seven MCP calls, and 200 inspected rows/eight columns. Each requested measurement had 199 finite values, so fit remained **partial**. The independently executed downloaded loader reproduced the sample and its `NA` markers. [Current acceptance](evidence/reliability-patch-live-verification.json) · [Loader verification](evidence/reliability-patch-loader-verification.json).

Earlier failed attempts remain recorded. The [reliability correction](RELIABILITY_PATCH.md) separately tests the exact GitHub preview that previously returned HTML; the successful deployed audit selected an already-raw URL. The release passes 181 backend and 34 frontend tests in [CI](https://github.com/Raghuvansyn/datasetfit/actions/runs/53106317752).

Free hosting can cold-start and lose temporary runs. Sample checks do not certify complete coverage, semantics, licensing, or causality. The captioned demo labels historical captures, and a [static fallback](https://datasetfit-research-lab.snappybunch128.chatgpt.site) preserves recorded evidence. DatasetFit gives analysts a concrete, inspectable next decision.
