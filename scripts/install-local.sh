#!/usr/bin/env bash
# Local install implementation. The public installer has already loaded the environment.
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/install-common.sh"
cd "$PRISM_ROOT"

case "${1:-}" in
  local)
    if [[ ${PRISM_INSTALL_DRY_RUN:-0} == 1 ]]; then
      printf '%s\n' 'Plan: create .venv with Python 3.12, install locked Python/npm dependencies, and build frontend/dist.'
      exit 0
    fi
    local_python=${PYTHON:-python3.12}
    if [[ -z ${PYTHON:-} ]] && ! command -v python3.12 >/dev/null; then local_python=python3; fi
    prism_need "$local_python"
    prism_need make
    prism_need node
    prism_need npm
    "$local_python" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))' ||
      prism_die 'The locked source install requires Python 3.12. Set PYTHON to its executable.'
    node -e 'process.exit(Number(process.versions.node.split(".")[0]) >= 22 ? 0 : 1)' ||
      prism_die 'Node.js 22 or later is required to build the web application. Node.js 26 LTS is recommended.'
    if [[ -x .venv/bin/python ]]; then
      .venv/bin/python -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))' ||
        prism_die 'The existing .venv uses another Python version. Move it aside before installing.'
    fi
    "$local_python" -m venv .venv
    # Make receives a fixed target. The selected executable has already run as a single argument.
    unset PYTHON
    make setup-deps
    make build
    printf '%s\n' 'Local installation complete. Start Prism with ./scripts/run-local.sh'
    ;;
  docker)
    image=$(prism_local_image)
    if [[ ${PRISM_INSTALL_DRY_RUN:-0} == 1 ]]; then
      printf 'Plan: build the local Docker image %s using the repository Dockerfile.\n' "$image"
      exit 0
    fi
    prism_need docker
    docker build --tag "$image" .
    printf '%s\n' 'Local image built. Start Prism with ./scripts/run-local.sh --mode docker using the same settings.'
    ;;
  *) prism_die 'Use scripts/install.sh --mode local or --mode docker.' ;;
esac
