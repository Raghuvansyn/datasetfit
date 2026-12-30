# Judge DatasetFit in two minutes, then try a fresh question

Open the [live DatasetFit app](https://datasetfit-live.onrender.com). No installation, account, or visitor-supplied API key is needed. The free host can take 50 seconds or more to wake. **Retry connection** only checks health. The [static fallback](https://datasetfit-research-lab.snappybunch128.chatgpt.site) provides the same three featured captures without waiting for the Python host; it cannot run a new question.

| Time | Action | What to inspect |
| --- | --- | --- |
| 0:00–0:30 | Open **A useful reason to stop**: [daily Gapminder audit](https://datasetfit-research-lab.snappybunch128.chatgpt.site/?run=449a9b1b38024e25ab15b0aac87e6de6#results). | The question contract precedes discovery. Requested columns exist, but documented five-year observations cannot support daily analysis. |
| 0:30–0:55 | Inspect **What can I do instead?** and the execution trail. | Advice cites recorded checks and flags a change of question. Verified Exa/Firecrawl receipts preserve a real 502 and subsequent recovery. Suggestions have not been executed. |
| 0:55–1:20 | Open **A sample worth investigating**: [daily bike demand](https://datasetfit-research-lab.snappybunch128.chatgpt.site/?run=a323adc79cc949be8bf87c51a3b569a8#results). | All five explicit fields and 200 daily sample rows are present. Download its report and loader; complete coverage and meaning still need review. |
| 1:20–1:40 | Open **Delhi air quality**: [first attempt](https://datasetfit-research-lab.snappybunch128.chatgpt.site/?run=cd11d3da3d4444a2a9478a4ae0505288#results). | Providers executed, but the CSV download failed. Zero rows were inspected, coverage/counts remain unknown, and no loader is offered. |
| 1:40–2:00 | Inspect the [hosted penguins acceptance](evidence/hosted-acceptance.json), [report](evidence/hosted-penguins-report.md), and [loader verification](evidence/hosted-loader-verification.json). | A new browser question on Render verified Exa and Firecrawl, inspected 200 rows, and identified missing numeric measurements. The downloaded loader reproduced those findings. |

## Ask your own public-data question

In the [live app](https://datasetfit-live.onrender.com), choose **Start a new audit**, enter a question, and select **Run audit**. A bounded audit can take up to four minutes, beyond the two-minute evidence review above. One example is: “Can I compare bill length and body mass across Palmer penguin species using one row per penguin, while checking missing measurements before analysis?” Optional explicit columns: `species, bill_length_mm, body_mass_g`. A fresh result is not guaranteed to match the saved acceptance run.

Review the proposed interpretation before treating its aliases as valid. Check provider receipts, sample findings, advice, and token usage. Download the report and eligible loader before leaving. Fresh runs belong to the originating browser session; their URLs are not public sharing links and access lasts at most 24 hours. An independent client received 404 for the accepted run's JSON, report, and loader.

Use public information only: questions reach the model, Produck, and downstream providers; free Gemini processing may improve Google products. The free service permits 3 accepted attempts/session/day, 5/IP/day, 20 globally/day, and one active audit. Host resets can erase sessions, runs, and counters. Failed audits remain visible, and the UI does not automatically resubmit them; the [first hosted attempt](evidence/hosted-penguins-failed-attempt.md) failed before MCP and remains recorded. [Hosting scope](HOSTED_DEPLOYMENT.md).

## Understand the evidence

A **Captured audit replay** is a historical run, not a fresh execution. Replay and advice display make no new model/provider calls and do not modify the original question or snapshot. A downloaded live loader fetches its public source only when separately executed; it returns at most 200 rows, not the full dataset. The synthetic sample is separately labeled and is not live integration evidence.

The hosted penguins acceptance used eight model calls, eight MCP calls, and one sample fetch, reporting 75,477 input and 763 output tokens (76,240 total). Its three requested fields existed, but only 199/200 values in each measurement column were finite. The run completed while candidate fit remained **partial**. Neither completion nor successful service receipts certify full coverage, uniqueness of individuals, licensing, meaning, or causal validity.

See the [validation record](VALIDATION.md), [controlled route policy](route_policy.py), and [submission write-up](SUBMISSION_WRITEUP.md). The repository and short write-up are the submission artifacts; the demo video is optional under the organizer's latest clarification.
