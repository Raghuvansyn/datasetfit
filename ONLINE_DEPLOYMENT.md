# Online judge demo

The public judge build hosts DatasetFit's interactive interface, a fixed synthetic sample demonstration, and the three featured captured real audits. It needs no installation, account, API key, or running local computer.

It is an **exported demonstration**, not an online live research service. The sample demonstration is generated with DatasetFit's actual Python engine at export time. The real audits retain their original questions, observations, provider receipts, failures, and token measurements. Next-step advice and downloadable reports/loaders are generated from those records with the same code used by the local app.

Visitors can open the sample, explore each captured audit, expand evidence and next steps, and download the available research artifacts. Starting a new audit clears the form and displayed result. Fresh research is disabled in this build; editing a question does not execute it or change the captured evidence. The public interface explains this distinction.

## Rebuild the static bundle

Use the Python environment installed from `requirements-lock.txt`:

```sh
python scripts/export_public_demo.py --output /absolute/path/to/site/dist
```

The output is standalone static HTML, CSS, JavaScript, public JSON evidence, reports, and eligible Python loaders. Deploy the directory at the domain root on a static host. No Python runtime, background process, model login, or Produck credential is deployed. Never include `.env`, credential files, local authentication directories, or runtime traces.

Public-mode routing accepts only bundled run identifiers and the fixed sample demonstration. It does not forward a visitor's text to Produck, a model, or the local server. A downloaded live-data loader contacts its public source only when someone separately runs that Python file.

## Fresh online research

The Python live backend remains available in this repository. A future live deployment needs a persistent Python host, one application worker, a server-held Produck API key, and a compatible hosted model API account. The local Codex login is not a deployable server credential and is not copied to hosting.

The implemented API adapter requires `MODEL_BACKEND=api`, `MODEL_API_KEY`, `MODEL_NAME`, and an HTTPS `MODEL_BASE_URL` supporting Chat Completions function tools and `max_completion_tokens`. It must be validated with the selected provider before claiming cloud live readiness. See [.env.example](.env.example).

Public live access also needs access control, per-user and global budgets, a provider spending limit, and an appropriate persistence/retention policy. The prototype's two-active-run limit is concurrency control, not a spending quota. Until those requirements are configured and verified, the public build remains a clearly labeled demo and evidence viewer.
