# Planner reliability correction — January 1, 2027

This is a scoped reliability repair. The user-facing feature set, Render service and Free plan, model provider, route policy, four-minute audit timeout, eight-model-request limit, and twelve-tool-call limit are unchanged. Deployment acceptance is recorded separately after publication.

## Failure evidence and correction

Two fresh audits of the original penguin question failed on the earlier deployed runtime. One stopped during connection/tool-definition loading. The second connected but repeatedly proposed calls that were rejected before dispatch; the old log did not identify the rejection category. These [failed attempts](evidence/submission-preflight-failures.json) remain available and are not rewritten as successes.

An offline reproduction confirmed that the old API search-code guard rejected harmless query strings containing words such as `fetch` and `process`. That is a demonstrated defect, but the saved failed audit does not establish which rejected proposal caused its loop.

API planning now supplies strict structured search arguments. The app validates the original JSON, rejects duplicate keys, mixed operations, credentials, extra fields and invalid limits, then emits one JSON-quoted catalog search or route-metadata lookup. Query text stays data; model-authored JavaScript is not accepted on this API path. Actual Produck `search`/`execute` tools and their advertised descriptions remain central. The optional local Codex adapter retains its existing interface.

Rejected proposals now create sanitized activity events. Successful discovery is still required before execution. The app still independently retrieves route metadata, enforces public-data restrictions, constructs controlled execution calls, and verifies actual receipts. No rejected proposal increments the dispatched-tool counter.

MCP connection and `tools/list` can retry once for identified transient setup failures, before any tool execution. Authentication, rate-limit, schema, policy and cancellation failures are not automatically retried. Work after a successful connection is never replayed by this startup retry. Setup validates the actual `code: string` transport and rejects duplicate/incompatible tool definitions. Public errors retain safe categories without raw exceptions or credentials.

## Verification before deployment

- [Offline verification](evidence/planner-repair-offline.json): the full Python 3.11/3.13 matrix, frontend checks, dependencies and static export. Test counts are recorded in the machine-readable evidence.
- [Real local acceptance](evidence/planner-repair-local.json): the unchanged open-ended penguin question completed, inspecting 200 rows/eight columns and finding 199 finite values in each requested measurement. Seven model requests, six MCP calls, one sample fetch and 26,537 provider-reported tokens. Only Exa execution was verified; cross-service corroboration was **not** established. This is local-engine evidence, not hosted acceptance. It preceded the final startup-schema guard; the guard was then independently checked against the live router.
- [Current router setup](evidence/planner-repair-setup.json): actual tool definitions passed the final strict schema check, with no model requests or tool execution.

Offline fault injection covers setup-only retry, no replay after execution, cancellation, authentication/schema failures, typed search validation, rejected-call recovery, actual `code` transport, private error boundaries and unchanged execution restrictions.

Free-host sleep/restarts and upstream capacity remain external limits. A bounded sample does not certify complete data coverage, semantics, units, licensing or causality. Costs and Produck credit consumption remain unmeasured. Earlier successful tests establish only their recorded scope; fresh hosted acceptance must pass before submission readiness is claimed.

## Follow-up: align catalog guidance with the route policy

The first fresh hosted acceptance of `ad38b9b` still failed after discovery because execution proposals were rejected. A separate instrumented local reproduction identified repeated proposals for `tavily:post:/search`, a POST route outside this application's existing vetted set. The public hosted events do not establish which route was proposed in that hosted attempt. Both records remain in [failure evidence](evidence/policy-recovery-failures.json).

The API tool schema now advertises only the existing two vetted POST IDs or GET syntax, with minimal typed POST bodies. Scoped catalog guidance points to permitted web-search and public-page extraction capabilities. Policy rejection feedback explains the fixed reason, directs the planner to correct parameters or choose a permitted alternative, and discourages repeating the same rejected proposal. Only whitelisted application-authored reasons appear in activity events. The independent metadata check, authoritative route policy, public URL protections, request limits, and provider configuration remain unchanged.

[Full offline verification](evidence/policy-recovery-offline.json) passes 215 backend tests on each of Python 3.11 and 3.13 plus 34 frontend tests. New regressions cover unsupported-route rejection and recovery, repeated rejection without another metadata call, valid parameter correction, schema guidance, and private-error redaction.

A separate [local real acceptance](evidence/policy-recovery-local.json) completed the original open-ended penguin brief in six model requests/six MCP calls, with matching Exa and Firecrawl HTTP 200 receipts. It inspected 200 rows and retained partial fit, reporting 35,469 tokens. This is local acceptance; fresh hosted acceptance remains a release gate and is documented separately after deployment.

## Final hosted acceptance

Runtime `d6e9d3` passed two fresh public audits after this correction, with verified Exa/Firecrawl receipts, reproduced downloaded loaders, and preserved partial findings. The Gapminder run also recovered from one actual temporary model error within budget. See [final readiness](FINAL_READINESS.md) for exact metrics, retained failures, browser/media verification limits and free-host constraints.
