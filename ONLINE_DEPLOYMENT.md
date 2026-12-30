# Online DatasetFit

## Live public app

[datasetfit-live.onrender.com](https://datasetfit-live.onrender.com) runs the Python application on Render Free with a server-held Produck key and Gemini 3.5 Flash Lite API planner. Visitors can submit their own public-data question without an account or API key. A fresh browser-submitted penguins audit completed on December 31, 2026 IST with verified Exa/Firecrawl execution, 200 inspected rows, a partial sample-fit result, and downloaded report/loader. The loader separately reproduced its bounded sample. [Acceptance](evidence/hosted-acceptance.json) · [Loader verification](evidence/hosted-loader-verification.json) · [Deployment configuration](HOSTED_DEPLOYMENT.md).

The free service may take 50 seconds or more to wake. **Retry connection** makes a health request only, never a repeated audit submission. Audits have a four-minute budget, at most eight model requests and twelve MCP calls. Admission permits one active audit and 3 accepted attempts/session/day, 5/IP/day, and 20 globally/day. Provider failures and capacity limits can prevent a fresh result; the failed first browser attempt remains in the evidence.

Fresh runs and downloads are owned by the originating HttpOnly browser session, accessible for at most 24 hours, and not shareable with other browsers. Independent HTTP access returned 404 for the accepted run's JSON/report/loader. Render Free storage is ephemeral: resets can erase sessions, runs, and counters, so download needed evidence promptly. Daily quotas are not a persistent spending cap. Public captured audits remain shareable.

Use public information only. Questions pass to the model, Produck, and downstream providers; free Gemini data may be used to improve Google products. No model/Produck key or local Codex login is included in browser assets. Health readiness indicates configuration, not verified authentication or guaranteed provider availability.

## Static fallback

The [original Sites deployment](https://datasetfit-research-lab.snappybunch128.chatgpt.site) is a separate, credential-free evidence viewer. It contains a fixed synthetic sample and three featured captured real audits. It does not execute fresh questions; its live CTA opens the Render application.

The sample is generated at export time with DatasetFit's Python engine. Captured records retain their original questions, observations, receipts, failures, and token measurements. Next-step advice, reports, and eligible loaders use the same code as the live/local app. Visitors can inspect and download artifacts without a backend. **Start a new audit** only clears that static workspace; editing a question does not execute it or change evidence.

## Rebuild the static bundle

Use the environment installed from `requirements-lock.txt`:

```sh
python scripts/export_public_demo.py --output /absolute/path/to/site/dist --live-url https://datasetfit-live.onrender.com
```

The optional `--live-url` adds links to the separate live service; it does not turn the export into a backend. Output is standalone HTML/CSS/JavaScript, allowlisted public JSON, reports, and eligible Python loaders. Deploy the directory at the domain root of a static host. Never include `.env`, credential files, authentication directories, or private runtime traces.

Static-mode routing accepts only bundled identifiers and the fixed sample. It does not forward a visitor's text to Produck, a model, or the local server. A downloaded live-data loader contacts its public source only when someone separately executes the Python file. For a fresh Python deployment, follow [HOSTED_DEPLOYMENT.md](HOSTED_DEPLOYMENT.md); use exactly one worker and retain the admission, session, budget, pause, and ephemeral-state disclosures.
