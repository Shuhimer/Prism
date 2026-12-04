# Connect an internal deployment to Prism

English · [한국어](enterprise-directory.ko.md)

Keep the tagged Prism source or image as the upstream release. Keep your Helm overlay, identity-provider configuration and any private directory implementation in your deployment repository. The same Prism frontend serves all three directory options.

| Integration | Configure in the private deployment |
| --- | --- |
| Prism metadata database | Set `PRISM_DATABASE_URL` for PostgreSQL in the existing runtime Secret. Source databases for analytics are configured separately in connection settings. [Runtime Secret](helm-manual.md#runtime-secret) |
| Organization sign-in | Supply the trusted issuer, audience, JWKS and workspace claim names. For another sign-in protocol, have your gateway forward a signed bearer JWT Prism can verify. Preserve the existing stable `sub` when upgrading. [SSO and gateway](oidc-gateway.md) |
| People and departments | Use the built-in workspace account directory, connect an internal HTTP directory, or install one Python entry point for a private SDK. |

## Choose a directory

**Built-in.** No additional settings are required. The picker searches registered workspace accounts. Internal dashboard sharing also accepts a known account ID, including an invitation before first sign-in. Selecting a person in the directory does not create an account or alter workspace membership.

**HTTP.** Use the normal release image and add an internal Helm overlay:

```yaml
runtime:
  existingSecret: prism-runtime
  directoryProvider: http
  directoryUrl: https://directory.internal.example/prism
  directoryTimeoutSeconds: 60
```

Store an optional service bearer token in the runtime Secret as `PRISM_DIRECTORY_TOKEN`. The corresponding environment settings are `PRISM_DIRECTORY_PROVIDER`, `PRISM_DIRECTORY_URL` and `PRISM_DIRECTORY_TIMEOUT_SECONDS`. The HTTP socket timeout defaults to 60 seconds. Route the API pods to the directory and install the internal CA when needed. Roll out the API processes after changing an environment-based credential. Keep the directory token and HR database credentials on the server.

**Python.** Package your private implementation as a wheel. In its `pyproject.toml`, register a synchronous callable with this signature:

```toml
[project.entry-points."prism.directory.v1"]
corporate = "company_directory.provider:query"
```

`query(operation: str, request: dict) -> dict` uses the same inputs and return value as the HTTP service below. The private package owns its SDK or read-only HR connection, timeout and visibility rules. Return a page of matching records. Keep names and email addresses out of the subject ID field.

Example private Dockerfile, with your adapter and its dependencies in a local wheelhouse:

```dockerfile
ARG PRISM_IMAGE
FROM ${PRISM_IMAGE}
USER root
COPY wheelhouse/ /tmp/wheelhouse/
RUN python -m pip install --no-index --find-links=/tmp/wheelhouse company-directory==1.0.0 && rm -rf /tmp/wheelhouse
USER 10001:10001
```

Build with `--build-arg PRISM_IMAGE=<your-pinned-Prism-image>`, use the derived image in the existing deployment and set `runtime.directoryProvider: corporate`. Use a wheel compatible with the app's Python version and dependency lock. No frontend build or modification to the Prism checkout is required for this integration.

## Version 1 provider contract

For HTTP, Prism sends JSON by POST to `<base>/v1/people`, `<base>/v1/units` or `<base>/v1/resolve`. For Python, the operation argument is `people`, `units` or `resolve`. The server supplies the authenticated workspace and actor. The provider must apply the directory visibility rules for that workspace, actor and purpose on **all three operations**, including ID resolution. Accept calls from the trusted Prism service only.

The purpose is `share` for dashboard invitations and `transfer` for report schedule ownership.

```json
{"workspace":"finance","actor":"subject-17","purpose":"share","board_id":"weekly","params":{"q":"Lee","unit_id":"sales","limit":30}}
```

| Operation | Parameters | Items in a successful page |
| --- | --- | --- |
| `people` | Search text `q`, optional `unit_id`, page limit and optional cursor | `{"subject":"subject-21","display_name":"Alex Lee","unit_name":"Sales"}` |
| `units` | Optional `parent_id` for children, page limit and optional cursor. An empty parent requests the root. | `{"id":"sales","name":"Sales"}` |
| `resolve` | `subjects`, up to 100 stable IDs | Visible people with the requested IDs. Omit inaccessible or unknown people. |

Return HTTP 200 or a Python dictionary of the form `{"items":[...],"next_cursor":null}`. Lists return up to the requested limit (at most 30). Use an opaque string cursor for the next page. Resolution uses no cursor. Empty results are valid. The app expects stable unique IDs within each page. Department names are optional for people. Directory failures leave saved IDs intact.

## Verify an upstream upgrade

1. With the built-in provider, sign in as a board owner. Search for a workspace member and also try inviting a known ID directly.
2. With your provider, expand a department and search for two people with the same name. Verify the selected subject matches the sign-in subject and that an actor in another workspace sees only their allowed records.
3. As a workspace administrator, transfer a report schedule after reviewing its recipients. The destination must be an active Prism member with edit access to the dashboard. Check that a viewer cannot use the sharing directory as the owner.
4. Stop the directory service temporarily. Open an existing dashboard, verify previously saved grants, and restore the service. Rehearse the same checks with the next upstream release and the same internal overlay.

Directory selection supplies a candidate. The dashboard or schedule endpoint authorizes the change. Cross-workspace guest grants still use the recipient workspace and exact subject, and scheduled email recipients remain email addresses.
