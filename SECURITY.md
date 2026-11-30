# Security policy

English · [한국어](SECURITY.ko.md)

## Reporting a vulnerability

Contact the repository owner privately. Use GitHub's **Report a vulnerability** feature when enabled. Otherwise, arrange a private channel with the owner. A dedicated security contact and response SLA have yet to be designated.

Keep credentials, tokens, connection strings, personal data and exploit details out of public issues, pull requests and logs. Include the affected commit or release, execution mode, reproduction conditions and a minimal example with secrets removed.

## Deployment boundaries

- Local mode is designed for one user on a trusted machine and runs without authentication. Use cluster mode with OIDC for a multi-user deployment.
- Inject API and worker credentials, model signing keys and AI/SMTP encryption keys through secrets. Store backup keys separately.
- Configure an isolated executor, network policies and resource limits before enabling arbitrary Python.
- Review the data sent to connectors, AI providers and SMTP against organizational policy.

Consult the [deployment acceptance checklist](docs/operations/production-readiness.md) and the [installation guide](docs/install/README.md). The deployment owner defines supported versions, update cadence and incident response ownership.
