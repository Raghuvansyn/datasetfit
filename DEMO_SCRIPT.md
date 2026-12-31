# DatasetFit — narrated walkthrough

**Target length:** 1 minute 50 seconds to 2 minutes. Narration only; no music is needed. Use the existing application and saved evidence. This recording plan does not require another paid or quota-consuming audit.

## Recording plan and narration

| Time | Screen | Narration |
| --- | --- | --- |
| 0:00–0:14 | Open the app. Show the research-question form without submitting it. Title: **DatasetFit — evidence before analysis**. | “Before building an analysis, we need to know whether the data can answer the question. DatasetFit makes that decision visible: what fits, what needs investigation, and what would require changing the brief.” |
| 0:14–0:31 | Open the Gapminder Evidence Lab card, **A useful reason to stop**. Keep **Captured audit replay** visible. Show the original daily question and interpreted requirements. | “Here is a captured live audit. The request asks whether standard Gapminder data supports daily country-level analysis. DatasetFit interprets the requirements before searching, while keeping the original question intact.” |
| 0:31–0:48 | Show requested columns, temporal check, and source evidence. Add a simple caption: **Requested: daily · Documented observations: every five years**. | “The requested columns are present. But the source documents observations five years apart, and the inspected timestamps do not establish daily coverage. The relevant finding is a mismatch between the question and the data.” |
| 0:48–1:07 | Open **What can I do instead?** and expand supporting evidence. Show **Keep the daily question**, then **Consider comparisons at documented observation times**. | “The next-step advice explains what to check while preserving the question and its source restrictions. A comparison at documented observation times is offered separately, clearly marked as changing the question. These are suggestions grounded in recorded checks; no repair runs automatically.” |
| 1:07–1:29 | Show the final deployed penguin report, or the same captured result in its original browser session. Keep caption **Captured live audit · 200 rows × 8 columns**. Scroll to numeric checks and partial assessment. | “A second captured audit inspects penguin measurements. Our latest deployed run checked 200 rows across eight columns. It found 199 finite numeric values in each requested measurement and returned a partial assessment. That is a sample finding, not a certificate for the whole dataset.” |
| 1:29–1:47 | Show Exa and Firecrawl verified receipts, then the report and loader download options. Finish with app URL and repository. | “Produck powers actual tool discovery and execution. Matching Exa and Firecrawl receipts make that integration inspectable. The report and reproducible loader carry the evidence forward. DatasetFit helps an analyst choose the next step before investing in the wrong analysis.” |

Allow a few seconds for scrolling and the closing frame. Read the narration once at a comfortable pace; shorten pauses rather than speeding through the evidence.

## Screens to prepare

1. **Application form:** [DatasetFit live](https://datasetfit-live.onrender.com). Recording the form does not require submitting a new audit.
2. **Gapminder replay:** [captured daily-resolution audit](https://datasetfit-research-lab.snappybunch128.chatgpt.site/?run=449a9b1b38024e25ab15b0aac87e6de6#results). This is a replay, with no new model or provider calls.
3. **Penguin evidence:** [final deployed report](evidence/hosted-release-report.md) and [verification receipts](evidence/hosted-release-verification.json). The private fresh-run page may only work in the browser session that created it; use the saved report if that session is unavailable.
4. **Closing frame:** `datasetfit-live.onrender.com` and `github.com/Raghuvansyn/datasetfit`.

## Accuracy checklist for the recording

- Keep **captured live audit** labels visible. Do not cut from pressing “Run audit” to an older result as if it were the same fresh execution.
- The Gapminder argument combines source documentation and sample checks. A missing date in a bounded sample alone does not prove that the complete dataset lacks that date.
- Say **199 finite numeric values**, not “199 nonempty cells.” Text such as `NA` can be nonempty while failing the numeric check.
- The final penguin result is **partial**. Its 200 inspected rows do not establish whole-dataset suitability or one-row-per-individual uniqueness.
- Show next-step advice as advice. It does not silently change the request, select another dataset, or execute a repair.
- Avoid narrating API budgets or every implementation detail. The repository contains those details and the recorded evidence for judges who want to inspect them.

## Optional closing answer if a judge asks “Why this project?”

“The useful output is a decision with evidence. A dataset can look relevant and contain every requested column, yet still fail the analysis because the time resolution or measurements do not fit. We built the audit around catching that mismatch and showing an honest next step.”

## Prepared recording

The submission package includes `DatasetFit-demo.mp4`: 112 seconds, 1920×1080 at 24 fps, with generated narration and burned-in captions. [Watch the narrated demo publicly](https://datasetfit-research-lab.snappybunch128.chatgpt.site/demo/) or [download the MP4](https://datasetfit-research-lab.snappybunch128.chatgpt.site/media/DatasetFit-demo.mp4). The video is hosted alongside the public evidence gallery; the source repository links to it. [Captions](DEMO_CAPTIONS.srt) · [Media verification](evidence/demo-video-verification.json). Actual app captures and recorded-test graphics are labeled; the video does not stage a fresh provider execution. Full-video decoding and file integrity were checked. Independent local speech-to-text checks of selected passages, without the intended script, confirmed the corrected count of 199 and removal of the identified unrelated phrases. A final human listen is still needed for pronunciation, pacing, and caption alignment.
