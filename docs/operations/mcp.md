# MCP endpoint

English · [한국어](mcp.ko.md)

Prism exposes an opt-in, stateless MCP endpoint for programmatic access. Set `PRISM_MCP_ENABLED=1` to enable `POST /api/mcp`. It uses Streamable HTTP with JSON responses and protocol version `2025-06-18`; clients should send `Accept: application/json, text/event-stream`. Requests containing an `Origin` header are rejected.

For local deployments, set `PRISM_MCP_TOKEN` to a random secret of at least 32 characters and send it as a Bearer token. For example, generate one with `openssl rand -hex 32`. In cluster deployments, use the existing authentication mechanism instead. Keep credentials out of source control and restart Prism after changing its environment.

The available read-only tools are `list_datasets`, `dataset_overview`, `dataset_metadata`, `workspace_metadata`, `chart_catalog`, `read_chart_aggregates`, `analysis_catalog`, `analysis_guidance`, `recommend_analysis_features`, `validate_analysis`, and `get_analysis_result`. Set `PRISM_MCP_ALLOW_ANALYSIS=1` to additionally enable `run_analysis`. MCP does not expose UI actions or administrative writes.

For a local server, test initialization with the configured token:

```sh
curl -sS http://localhost:8000/api/mcp \
  -H "Authorization: Bearer $PRISM_MCP_TOKEN" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"curl","version":"1.0"}}}'
```

To inspect the available tools, use the same headers with `-d '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}'`. Use your deployment's actual URL and authentication in place of the local example.

## Scope and deployment

Keep a local installation on loopback. The MCP token protects only this endpoint and grants access to all local workspaces. For a team, serve over HTTPS in cluster mode. The API checks signed JWTs, workspace memberships and account status on each call. Select a workspace with `?__workspace=<id>` or use the default. With Helm, put the two enablement flags in the Secret named by `runtime.existingSecret` and restart API pods. Do not configure a shared local token for cluster access.

Prism negotiates `2025-03-26`, `2025-06-18` or `2025-11-25`. Send the negotiated version as `MCP-Protocol-Version` after initialization. Each JSON request and response is limited to 1 MiB. Use pagination and select specific columns. Treat dataset names and labels as untrusted text. Results can include category labels and aggregate values. Only connect clients trusted to receive this data. Tool history records known tool names, outcomes and elapsed time without arguments or results.

## Try an analysis

1. Call `list_datasets` then `dataset_metadata` with the selected `dataset_id`. Use `offset` and `limit` to page.
2. For a grouped chart, call `read_chart_aggregates` with a `draft` containing `dataset_id`, `group_by`, `measure` and `aggregation`. Check the number of omitted groups before reporting rankings.
3. Call `validate_analysis` with the arguments below, substituting real names. If valid and execution is enabled, send the same arguments to `run_analysis`. This submits a job and consumes compute. Avoid automatic retries after an ambiguous submission.
4. Call `get_analysis_result` with `{"job_id":"<returned id>"}` until the job reaches a terminal status. A successful result contains bounded evidence. The client cannot save a dashboard or change the current browser screen.

```json
{"dataset_id":"<dataset id>","config":{"method":"descriptive","features":["sales"]}}
```
