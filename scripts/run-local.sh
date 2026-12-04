#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/install-common.sh"

prism_usage() {
  cat <<'USAGE'
Usage: scripts/run-local.sh [--mode local|docker] [--env-file FILE] [--dry-run]

Start the single-user web UI and API in the foreground. Press Ctrl+C to stop.
  local    Use the installed .venv and built frontend (default).
  docker   Use the local app image and persistent named Docker volume.

PRISM_LOCAL_PORT=8000   Loopback port for the web UI and API.
DATA_VIZ_DATA_DIR       Source mode data directory (default backend/.local).
PRISM_IMAGE=prism:local and PRISM_LOCAL_VOLUME=prism-local apply to Docker.
USAGE
}

prism_parse_args "$@"
port=${PRISM_LOCAL_PORT:-8000}
[[ $port =~ ^[0-9]{1,5}$ ]] && (( 10#$port >= 1 && 10#$port <= 65535 )) ||
  prism_die 'PRISM_LOCAL_PORT must be an integer from 1 to 65535.'
port=$((10#$port))
url="http://127.0.0.1:$port"

case "$PRISM_INSTALL_MODE" in
  local)
    data_dir=${DATA_VIZ_DATA_DIR:-"$PRISM_ROOT/backend/.local"}
    [[ $data_dir == /* ]] || data_dir="$PWD/$data_dir"
    if [[ ${PRISM_INSTALL_DRY_RUN:-0} == 1 ]]; then
      printf 'Plan: serve the built UI and API locally at %s with SQLite data in %s\n' "$url" "$data_dir"
      exit 0
    fi
    cd "$PRISM_ROOT"
    [[ -x .venv/bin/python && -f frontend/dist/index.html ]] ||
      prism_die 'Local installation is incomplete. Run ./scripts/install.sh --mode local first.'
    export DATA_VIZ_MODE=local DATA_VIZ_DATA_DIR="$data_dir" PRISM_STATIC_DIR="$PRISM_ROOT/frontend/dist"
    printf 'Starting Prism at %s (Ctrl+C to stop).\n' "$url"
    exec .venv/bin/python -m app.bootstrap.compute_runtime api --host 127.0.0.1 --port "$port"
    ;;
  docker)
    image=$(prism_local_image)
    volume=${PRISM_LOCAL_VOLUME:-prism-local}
    [[ $volume =~ ^[a-zA-Z0-9][a-zA-Z0-9_.-]*$ ]] ||
      prism_die 'PRISM_LOCAL_VOLUME must be a Docker volume name.'
    [[ -z ${DATA_VIZ_DATA_DIR:-} || $DATA_VIZ_DATA_DIR == /scratch/data ]] ||
      prism_die 'Docker stores its data in /scratch/data. Use PRISM_LOCAL_VOLUME to select the volume.'
    if [[ ${PRISM_INSTALL_DRY_RUN:-0} == 1 ]]; then
      printf 'Plan: run Docker image %s at %s using named volume %s mounted at /scratch.\n' "$image" "$url" "$volume"
      exit 0
    fi
    prism_need docker
    # Only reuse this launcher's running instance with the requested port and image.
    # An unrelated or stopped container keeps its name and its existing configuration.
    inspect_format='{{index .Config.Labels "io.prism.local.port"}} {{.State.Running}} {{.Config.Image}}'
    if state=$(docker container inspect --format "$inspect_format" "$volume" 2>/dev/null); then
      if [[ $state == "$port true $image" ]]; then
        printf 'Prism is already running at %s. Stop it first to apply a rebuilt image or changed settings.\n' "$url"
        exit 0
      fi
      prism_die 'A container already uses this name. Check it with docker ps -a or choose a distinct PRISM_LOCAL_VOLUME.'
    fi
    # Pass only explicit local feature settings. Docker takes their values from the environment.
    runtime_env=(--env DATA_VIZ_MODE=local)
    for key in PRISM_MODEL_SIGNING_KEY PRISM_CONNECTOR_ENCRYPTION_KEY PRISM_AI_ENCRYPTION_KEY \
               PRISM_DIRECTORY_PROVIDER PRISM_DIRECTORY_URL PRISM_DIRECTORY_TOKEN PRISM_DIRECTORY_TIMEOUT_SECONDS \
               PRISM_SMTP_ENCRYPTION_KEY PRISM_AI_ALLOWED_HOSTS PRISM_DEFAULT_LANGUAGE \
               PRISM_DEFAULT_TIMEZONE DATA_VIZ_MAX_UPLOAD_BYTES POLARS_MAX_THREADS DATA_VIZ_QUERY_THREADS; do
      if [[ -n ${!key:-} ]]; then runtime_env+=(--env "$key"); fi
    done
    printf 'Starting Prism at %s (Ctrl+C to stop).\n' "$url"
    exec docker run --pull=never --rm --read-only --name "$volume" \
      --label "io.prism.local.port=$port" --publish "127.0.0.1:$port:8000" \
      --mount "type=volume,source=$volume,target=/scratch" "${runtime_env[@]}" "$image"
    ;;
  *) prism_die 'The local launcher supports --mode local or --mode docker. Use install.sh for a cluster.' ;;
esac
