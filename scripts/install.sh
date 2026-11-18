#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/install-common.sh"

prism_usage() {
    cat <<'EOF'
Usage: scripts/install.sh [--mode local|docker|cluster] [--env-file FILE] [--dry-run]

  local    Install the locked Python/Node dependencies and build the web UI (default).
  docker   Build the single-user application image.
  cluster  Install the Helm release using your PostgreSQL, RabbitMQ, S3 and identity provider.

  --env-file FILE   Read literal KEY=VALUE lines. Exported variables take precedence.
  --dry-run         Preview the selected installation without changing it.
  --help            Show this help.

Examples and requirements: docs/install/README.md
Start a local installation: scripts/run-local.sh --mode local   (or --mode docker)
EOF
}

prism_parse_args "$@"
case $PRISM_INSTALL_MODE in
    cluster) exec bash "$PRISM_ROOT/scripts/install-cluster.sh" ;;
    *) exec bash "$PRISM_ROOT/scripts/install-local.sh" "$PRISM_INSTALL_MODE" ;;
esac
