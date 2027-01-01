#!/usr/bin/env bash
# Install Chromium and its system packages on a GitHub-hosted runner.
# The runner's first Ubuntu mirror sometimes stays connected at about 20 kB/s, so
# apt never fails over by itself. Bound each download, then drop that mirror.
# Usage: tools/install_ci_browser.sh [python]
set -euo pipefail
python="$(command -v "${1:-python}")"
mirrors="${PRISM_APT_MIRRORS:-/etc/apt/apt-mirrors.txt}"
read -ra limits <<< "${PRISM_APT_LIMITS:-120 180 240}"

download_only="$(mktemp)"
trap 'rm -f "$download_only"' EXIT
echo 'APT::Get::Download-Only "true";' > "$download_only"
chmod 644 "$download_only"

as_root() {
  sudo env "LD_LIBRARY_PATH=${LD_LIBRARY_PATH:-}" "$@"
}

downloaded=false
for limit in "${limits[@]}"; do
  # Only downloads are interrupted, never dpkg. apt resumes partial files.
  if as_root "APT_CONFIG=$download_only" timeout --kill-after=10 "$limit" \
    "$python" -m playwright install-deps chromium; then
    downloaded=true
    break
  fi
  echo "::warning::Browser packages did not download within ${limit}s."
  if [[ -f "$mirrors" ]] && (( $(grep -c . "$mirrors") > 1 )); then
    echo "Dropping mirror: $(head -n 1 "$mirrors")"
    as_root sed -i 1d "$mirrors"
  fi
done
if [[ "$downloaded" != true ]]; then
  echo "::error::Browser packages could not be downloaded."
  exit 1
fi

as_root "$python" -m playwright install-deps chromium
"$python" -m playwright install chromium
