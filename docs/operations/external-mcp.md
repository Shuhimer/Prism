# Connect an external MCP server

English · [한국어](external-mcp.ko.md)

A Prism administrator can let the AI agent read data from selected external MCP tools. Choose trusted endpoints and tools whose results are appropriate for the agent and its configured AI provider. The agent discovers and calls tools using configured server IDs.

Set `PRISM_EXTERNAL_MCP_SERVERS` in the Prism backend environment and restart the backend. Use a JSON object keyed by server ID. Each entry needs the complete Streamable HTTP endpoint and the exact names of the tools the agent may call. The server must advertise `readOnlyHint: true` for each selected tool. `token_env` optionally names a separate environment variable containing the destination's bearer token.

```sh
export PRISM_EXTERNAL_MCP_SERVERS='{
  "reports": {
    "url": "https://reports.example.com/api/mcp",
    "tools": ["list_datasets", "dataset_metadata"],
    "token_env": "REPORTS_MCP_TOKEN",
    "workspaces": ["replace-with-prism-workspace-id"]
  }
}'
```

Set `REPORTS_MCP_TOKEN` through the deployment's secret mechanism when using the example. For a second local Prism instance, enable its [MCP endpoint](mcp.md) and use its token with the destination's loopback URL, such as `http://127.0.0.1:8001/api/mcp`. Deploy HTTPS for non-loopback destinations and for all cluster connections.

In cluster mode, `workspaces` lists the **calling** Prism workspace IDs whose members may use that server. Omitting the list grants access to no cluster workspace. Each allowed workspace's members use the same configured service token. Scope that token and the destination account to the data those members may access. When connecting to another Prism cluster, select the **destination** workspace using the fixed URL's `?__workspace=<id>` query if needed. Put the JSON and token environment variables in the Helm Secret named by `runtime.existingSecret` and restart API and agent worker pods.

The destination must serve Streamable HTTP with JSON responses. Prism negotiates protocol versions `2025-11-25`, `2025-06-18` and `2025-03-26`. Each tool operation has a ten-second deadline, up to four discovery pages, and bounded request and result sizes. Prism uses the configured URL for every request and rejects redirects.

Ask the agent to list the datasets from `reports` to verify the example. If it cannot discover the server, check the calling workspace ID and the backend environment. If the server appears but the tool is unavailable, check the exact tool name, read-only annotation and destination account access.
