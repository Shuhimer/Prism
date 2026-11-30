# Organization sign-in and authentication proxy

English · [한국어](oidc-gateway.ko.md)

[Installation guide](../README.md) · [Platform services](../03-platform.md)

This example uses Keycloak, Traefik and oauth2-proxy. With an existing IdP or gateway, verify token forwarding and workspace claims.

## Prepare the IdP and client

Prism authenticates external OIDC/JWT tokens. You can use Entra ID, Keycloak or an existing compatible provider. For self-hosted Keycloak, use the [official container guide](https://www.keycloak.org/server/containers) and prepare:

- A pinned image, for example `quay.io/keycloak/keycloak:26.8.1`.
- A persistent PostgreSQL database and user for Keycloak, separate from Prism.
- `KC_DB=postgres`, `KC_DB_URL`, `KC_DB_USERNAME` and `KC_DB_PASSWORD` injected through a Secret.
- `KC_HOSTNAME=https://identity.example.com`. Behind a TLS-terminating proxy configure `KC_HTTP_ENABLED=true` and `KC_PROXY_HEADERS=xforwarded`. Restrict access to trusted proxies.
- Initialize with `KC_BOOTSTRAP_ADMIN_USERNAME` and `KC_BOOTSTRAP_ADMIN_PASSWORD`, then remove bootstrap credentials.
- Use the production `start` command. Keep `start-dev` private. Configure Keycloak clustering and caches separately when running replicas.

Example container startup, using a mode-600 secret file outside the repository:

```bash
docker run -d --name prism-keycloak \
  --env-file /secure/path/keycloak.env \
  --publish 127.0.0.1:8080:8080 \
  quay.io/keycloak/keycloak:26.8.1 start
```

In this example an HTTPS reverse proxy on the same host forwards `identity.example.com` to port 8080. On Kubernetes, use Deployment/Secret/Service/Ingress resources or the official Keycloak operator. Store state in external PostgreSQL and back it up separately.

Register realm `analytics`, confidential OIDC client `prism` and the exact redirect URI `https://analytics.example.com/oauth2/callback`. Include each user's `sub` and an **administrator-controlled** `workspace=analytics-team` claim. Users must not be able to edit this claim in profiles. Use RS256/ES256 signing and issuer JWKS supported by Prism. Place the actual bootstrap admin subject in `runtime.workspaceAdmins`. Email and subject may differ.

## Ingress and OIDC proxy

Choose a maintained controller or reuse your existing installation. Example with Traefik:

```bash
helm upgrade --install traefik traefik/traefik --version 42.3.0 \
  -n traefik --create-namespace --wait
```

Point DNS at the LoadBalancer and create TLS Secret `analytics-tls` in namespace `prism` using an organization certificate or cert-manager. Use controller-specific annotations.

Create Secret `prism-oidc` with keys `client-id` (`prism`), `client-secret` (from the IdP) and `cookie-secret` (base64 of 32 random bytes according to oauth2-proxy documentation). For example, with a private file at `/secure/path/oidc.env`:

```bash
kubectl -n prism create secret generic prism-oidc --from-env-file=/secure/path/oidc.env
helm upgrade --install prism-login oauth2-proxy/oauth2-proxy --version 10.7.1 \
  -n prism -f docs/install/examples/oauth-values.yaml --wait
```

Update domain, issuer and allowed email domains in [oauth-values.yaml](../examples/oauth-values.yaml). Apply group policy in the IdP. **Keep Prism's own ingress disabled** so the public route traverses the authentication proxy. Use Service/NetworkPolicy to restrict bypass paths.

Here `pass_authorization_header` forwards the **OIDC ID token as Authorization Bearer**. Include workspace in the ID token and match Prism issuer/audience to its `iss`/`aud` (client `prism`). If your organization requires access tokens, configure a gateway to forward the verified access token in Authorization. The `X-Forwarded-Access-Token` header produced by `pass_access_token` alone cannot authenticate Prism requests.

Test sign-in/out, session expiration, rejection of invalid audiences and expired JWTs, and workspace isolation. Verify the proxy removes or replaces incoming Authorization from outside. Dashboard share URLs use the same proxy policy. If anonymous sharing is required, scope a separate gateway policy to the specific share route and retain authentication on the rest of `/api`.
