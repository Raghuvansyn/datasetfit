# Existing Codex login as DatasetFit's planner

This local mode needs no model API key or additional model account. It uses the
bundled Codex CLI's supported saved ChatGPT login. Subscription usage and rate
limits still apply. The app never opens, copies, or exports Codex authentication
files. A successful health response checks configuration, not login validity.

Set these variables privately before starting the server:

```sh
export MODEL_BACKEND=codex
export PRODUCK_API_KEY_FILE=/absolute/path/to/private/produck.key
export CODEX_BIN=/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex
```

The file path is optional if `PRODUCK_API_KEY` is already set. The app reads at
most 4097 characters from the file and rejects oversized or whitespace-bearing
keys. Do not commit the file. `MODEL_API_KEY`, `MODEL_BASE_URL`, and `MODEL_NAME`
are used only by the separate `MODEL_BACKEND=api` mode.

The CLI starts in an empty temporary workspace with user configuration ignored,
ephemeral sessions, a read-only sandbox, no approval prompts, disabled shell,
browser, computer, app, plugin, hook, and subagent features, and no MCP server.
The Produck key and other service credentials are excluded from its environment.
Only bounded message history and actual router descriptions are sent as context.
The CLI proposes one structured action. Python retains Produck initialization,
actual MCP dispatch, code checks, twelve-call cap (including independent route
metadata checks), and sample verification.

Each planner invocation has a 45-second deadline, a 256-KiB prompt cap, a
512-KiB output cap, and a 64-KiB diagnostic cap. Cancellation and failure stop
the child process group. Unexpected CLI tool events fail the run. An event is
not a pre-execution security boundary; disabled tools and the read-only sandbox
provide restrictions. Discovery uses Produck's read-only search tool. Execution
accepts one strict JSON-only call proposal; Python constructs the executable
wrapper and independently verifies route metadata. Only public GET routes,
bounded Exa search, and single-page public Firecrawl scraping are allowed.
Headers, credentials, callbacks, browser actions, and managed routes are denied.

Raw JSONL, reasoning, diagnostics, and tool bodies are never saved or exposed by
DatasetFit. Only validated action/final JSON and numeric usage are consumed.
Codex-reported input/output token counts are retained; total tokens stay unknown
if the CLI does not report them. The model-call counter measures planner
invocations, not hidden internal retries. Health does not launch a model call.

This adapter passed offline subprocess tests and one real tool-free structured
planner smoke test using the existing ChatGPT login. That test reported 7,646
input tokens and 33 output tokens, with no total reported. Full credentialed
DatasetFit discovery, execution, and verification subsequently passed for the saved Gapminder audit; see VALIDATION.md for its measured scope.

Official references:

- [Non-interactive automation and saved login](https://learn.chatgpt.com/docs/non-interactive-mode)
- [Supported authentication](https://learn.chatgpt.com/docs/auth)
- [Configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference)
- [CLI event definitions](https://github.com/openai/codex/blob/main/sdk/typescript/src/items.ts)
