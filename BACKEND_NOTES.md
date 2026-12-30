# Backend handoff

Run from this folder with Python 3.11+ and a project-local virtual environment:

```sh
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000 --workers 1
```

The in-memory store keeps up to 25 runs, permits two active runs, and resets on restart. This MVP is for local single-user use; it has no authentication layer. Add authentication, durable storage, and deployment-level request limits before exposing it publicly.

## Environment and modes

The app reads `PRODUCK_API_KEY`, `MODEL_API_KEY`, `MODEL_NAME`, and optional `MODEL_BASE_URL` (default `https://api.openai.com/v1`) from the process environment. It does not load `.env` automatically. `.env.example` contains no secrets. Set credentials privately; never commit them.

The model endpoint must implement OpenAI-compatible Chat Completions function tools and `max_completion_tokens`. Compatibility with a particular model/provider has not been verified. Hosted Produck uses the official MCP Python SDK 2.4.1, Streamable HTTP, BearerAuth, and an explicit initialization handshake. Actual tool definitions are loaded from `tools/list`; no unverified SDK helper namespace is hardcoded.

Demo mode is offline and explicitly synthetic. It exercises the real sample parser against two invented CSVs and an unavailable-download fixture. Model tokens, credit spend, and external tool usage remain unknown/zero as appropriate; demo results are not live integration evidence.

Live mode is activated only by a `POST /api/runs` request with `mode: "live"`. It requires Produck credentials and either a configured model API or the existing local Codex login (see CODEX_RUNTIME.md). The model must discover before executing and must finish within seven research rounds plus one tool-free question-interpretation round, twelve MCP calls (including independent route metadata checks), and four minutes. The final planning round explicitly requests findings instead of another call. No automatic provider-operation retry occurs. The model can attempt bounded recovery after a reported tool failure. Responses and tool outputs are size-capped. Execute proposals must use a strict JSON literal; Python constructs the executable wrapper after independently retrieving route metadata. Only public GET routes and vetted bounded Exa search/Firecrawl scrape operations are allowed. Headers, credentials, callbacks, browser actions, and managed routes are denied.

## Sample verification

Only public HTTP(S) links on standard ports are fetched. Embedded credentials, private/reserved/mixed DNS addresses, and unsafe redirect destinations are blocked. The socket connects to a validated IP while TLS verifies the original hostname. DNS lookup, connection, and sample response have bounds; each sample has a 20-second total deadline and 256 KiB limit. Downloaded content is parsed as UTF-8 CSV or flat JSON, never executed. At most 200 rows and 60 columns are inspected. Oversized JSON, invalid headers, malformed quoted CSV, nested JSON, and HTML responses are rejected.

The fit label describes **the inspected sample**, not full dataset suitability. Explicit fields and tentative model-inferred column/type mappings are checked separately. No usable question contract or explicit fields means relevance stays unknown. ISO day/month/year observations are handled at their actual precision; bounded-sample absence never establishes full-dataset temporal/geographic absence. Exact region text in geographic columns is not geographic completeness. License and provenance are source claims until separately verified. No rows are invented for inaccessible samples. A loader is offered only for a non-rejected inspected candidate. It shares the app parser, fetch limits, and a previously observed column guard, and returns at most 200 rows; it does not prove full analytical fitness. Demo loaders contain synthetic rows and do not perform network requests.

## Evidence and usage

Activity events retain timestamp, stage, generic result, provider/tool label, duration, and status. Raw code, response bodies, headers, credentials, private reasoning, and exception text are not stored in those logs. Source URLs, published claims, sample observations, and unknowns are separate report fields.

Discovery and arbitrary returned JSON never prove provider execution. Application-controlled calls produce redacted `service_receipts` only from matching route IDs, a successful MCP envelope, and provider HTTP 2xx status. `verified_provider_ids` and `multi_service_verified` are calculated from those receipts. The saved Gapminder run verifies actual credentialed end-to-end behavior for that question; broader guarantees require further evidence. See VALIDATION.md.

Model token counts come only from provider `usage` fields. If any call lacks usage, total fields become `null`; `known_*` subtotals remain explicitly partial. Costs and Produck credits remain `null` until measured by their providers. A timeout may still have consumed tokens or credits.

## HTTP contract

- `GET /api/health`: configuration availability only; not a credential validation.
- `POST /api/runs`: `{question, region, start_date, end_date, required_columns: [], time_grain, mode}`; returns 202 and an ID.
- `GET /api/runs/{id}`: status, candidates, events, measured usage, and any redacted error.
- `GET /api/runs/{id}/report`: Markdown report.
- `GET /api/runs/{id}/loader`: deterministic Python loader, or 409 when no suitable inspected candidate exists.

Offline tests: `python -m unittest -v test_engine.py` and `python -m unittest discover -s tests -v`. Credentialed live evidence is recorded separately in VALIDATION.md. Offline mocked recovery tests are not presented as real provider outages.

Sources: [Produck quickstart](https://agentic.tryproduck.com/quickstart), [official MCP client SDK](https://py.sdk.modelcontextprotocol.io/client/), [MCP bearer auth](https://py.sdk.modelcontextprotocol.io/client/oauth/), [Chat Completions API](https://platform.openai.com/docs/api-reference/chat/create), [FastAPI static files](https://fastapi.tiangolo.com/tutorial/static-files/).
