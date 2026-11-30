# Connect an AI model server

English · [한국어](ai-provider.ko.md)

[Installation guide](../README.md) · [Optional services](../05-options.md)

Use an OpenAI-compatible HTTP or HTTPS endpoint that implements `/chat/completions` and function tools. A remote provider handles inference, so the Prism application server can run without a GPU. A text model can use all internal tools.

## Register a provider

1. To store tokens, generate a Fernet key once and place it in the runtime Secret as `PRISM_AI_ENCRYPTION_KEY`. Give all API and worker processes the same key, and keep a recoverable copy separately from the database. Keep the output private and generate a separate key for SMTP.

```bash
.venv/bin/python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

2. Set `PRISM_AI_ADMIN_SUBJECTS='["actual-subject"]'` for shared model administrators. In Settings, register a shared or personal model. Enter the base URI and optional token, then fetch the model list or enter its ID directly.
3. Set the maximum context window to the provider's actual capacity. The default is 1,048,576 tokens. Prism summarizes conversation and tool input at 80% of the window. Token counts for compatible APIs can be conservative estimates.
4. Test a text question, request a metadata-based chart suggestion, apply it and run the analysis. The multimodal capability test calls the actual provider. Its result affects whether Prism sends image inputs to that model.

To supply a server default with Helm:

```yaml
runtime:
  aiBaseUrl: https://provider.example.com/v1
  aiModel: provider-model-id
  aiTimeoutSeconds: 60
```

Store `PRISM_AI_API_KEY` only in the Secret. Prism appends `/chat/completions` to the API root and does not set a custom `max_tokens` or `max_completion_tokens`. Providers enforce their own output limits. A Responses-only endpoint needs a compatibility layer. `PRISM_AI_HOURLY_CALL_LIMIT` defaults to 100 calls per workspace per hour. [AI operations](../../operations/ai-agent.md)

<a id="내부망-ai-모델-주소가-거부될-때"></a>

## Allow an internal endpoint

For `http://192.168.10.20:8000/v1`, set the following in the API and worker environments and restart the processes:

```bash
export PRISM_AI_ALLOWED_HOSTS=192.168.10.20
```

For hostnames, allow the exact hostname entered in the UI. Omit the scheme, port and path. Accepted forms include `aaa.com`, `aaa.com,bbb.com` and the JSON array `["aaa.com","bbb.com"]`. Outer shell quotes are optional syntax for passing JSON. Configure CA trust for private TLS endpoints.

For Helm, add this to the existing runtime values and upgrade the release:

```yaml
runtime:
  aiAllowedHosts:
    - llm.internal
    - 192.168.10.20
```

API and worker pods share the ConfigMap and roll on checksum changes. They must be able to resolve and reach the destination. Inside a pod, localhost addresses that pod. Model discovery calls `/models` below the supplied base URL, usually ending in `/v1`. The UI distinguishes policy, DNS, connectivity, authentication and missing discovery routes without exposing the response body or token.

## Discovery succeeds but registration fails

Discovery uses the supplied token temporarily. Saving it requires a valid shared encryption key. The UI reports missing or invalid keys and disables token-bearing registration. Token-free models can still be saved. Restart API and workers after installing the key. Changing it makes existing tokens unreadable. Restore the original key, or deploy a replacement and re-enter each token. If registration still fails, check its HTTP status and error code, storage and registration permissions.
