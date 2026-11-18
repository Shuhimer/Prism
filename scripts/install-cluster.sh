#!/usr/bin/env bash
# Internal entry point for the cluster mode of the installer.
set +x
set -euo pipefail
umask 077

fail() { printf '%s\n' "$*" >&2; exit 1; }
[[ $# == 0 ]] || fail "Use the installer's cluster mode to set options."
scripts=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
chart="$scripts/../deploy/helm/prism"
config="$scripts/cluster_install_config.py"
namespace=${PRISM_NAMESPACE:-prism}
release=${PRISM_RELEASE:-analytics}
secret_mode=${PRISM_SECRET_MODE:-existing}
dry_run=${PRISM_INSTALL_DRY_RUN:-0}
case "$dry_run" in 0|1) ;; *) fail 'PRISM_INSTALL_DRY_RUN must be 0 or 1.' ;; esac
case "$secret_mode" in existing|create) ;; *) fail 'PRISM_SECRET_MODE must be existing or create.' ;; esac
[[ "$namespace" =~ ^[a-z0-9]([a-z0-9-]*[a-z0-9])?$ && ${#namespace} -le 63 ]] || fail 'Invalid PRISM_NAMESPACE.'
[[ "$release" =~ ^[a-z0-9]([a-z0-9-]*[a-z0-9])?$ && ${#release} -le 53 ]] || fail 'Invalid PRISM_RELEASE.'
for tool in helm python3; do command -v "$tool" >/dev/null || fail "Required command: $tool"; done

tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
values=()
for file_var in PRISM_HELM_VALUES PRISM_HELM_OVERLAY; do
  path=${!file_var:-}
  if [[ -n "$path" ]]; then
    [[ -f "$path" && -r "$path" ]] || fail "$file_var must be a readable values file."
    values+=(-f "$path")
  fi
done
python3 "$config" overrides "$secret_mode" > "$tmp/overrides.json"
if [[ -n ${PRISM_WORKSPACE_ADMINS:-} ]]; then
  # A supplied administrator map replaces the complete file-sourced map.
  # Clear it first because Helm otherwise recursively merges workspace keys.
  printf '%s\n' '{"runtime":{"workspaceAdmins":null}}' > "$tmp/reset-admins.json"
  values+=(-f "$tmp/reset-admins.json")
fi
values+=(-f "$tmp/overrides.json")

# Ask Helm to merge values using its own parser. This also resolves a custom
# existingSecret in an operator's values file, without a YAML dependency.
mkdir -p "$tmp/settings/templates"
printf '%s\n' 'apiVersion: v2' 'name: settings' 'version: 1.0.0' > "$tmp/settings/Chart.yaml"
cat > "$tmp/settings/templates/values.yaml" <<'EOF'
{{ dict "apiVersion" "v1" "kind" "ConfigMap" "metadata" (dict "name" "settings") "data" (dict "runtime" (.Values.runtime | toJson) "image" (.Values.image | toJson) "pythonPreparation" (.Values.pythonPreparation | toJson)) | toJson }}
EOF
secret=$(helm template "$release" "$tmp/settings" -f "$chart/values.yaml" "${values[@]}" |
  python3 "$config" effective)

helm lint "$chart" "${values[@]}"
helm template "$release" "$chart" --namespace "$namespace" "${values[@]}" >/dev/null
if [[ "$dry_run" == 1 ]]; then
  printf 'Cluster dry run OK (release=%s namespace=%s secret=%s mode=%s).\n' "$release" "$namespace" "$secret" "$secret_mode"
  exit 0
fi
command -v kubectl >/dev/null || fail 'Required command: kubectl'
printf 'Installing cluster release (release=%s namespace=%s secret=%s mode=%s).\n' "$release" "$namespace" "$secret" "$secret_mode"
kube=(kubectl)
context=()
if [[ -n ${PRISM_KUBE_CONTEXT:-} ]]; then
  kube+=(--context "$PRISM_KUBE_CONTEXT")
  context+=(--kube-context "$PRISM_KUBE_CONTEXT")
fi

# kubectl returns no object for --ignore-not-found; a transport or RBAC error
# must stop the install. No Secret payload is captured in a shell variable.
check_secret() {
  "${kube[@]}" -n "$namespace" get secret "$secret" --ignore-not-found -o json |
    python3 "$config" stored "$secret_mode"
}

state=$(check_secret)
if [[ "$state" == missing ]]; then
  [[ "$secret_mode" == create ]] || fail 'Runtime Secret not found; provision it first or select PRISM_SECRET_MODE=create.'
  ns=$("${kube[@]}" get namespace "$namespace" --ignore-not-found -o name)
  if [[ -z "$ns" ]]; then
    "${kube[@]}" create namespace "$namespace" >/dev/null ||
      "${kube[@]}" get namespace "$namespace" -o name >/dev/null
  fi
  # Create only. Never apply/replace a Secret or persist a last-applied copy.
  # Some API errors echo the submitted object, so do not relay their bodies.
  if ! python3 "$config" manifest "$secret" "$namespace" |
       "${kube[@]}" -n "$namespace" create -f - -o name >/dev/null 2>/dev/null; then
    state=$(check_secret)
    [[ "$state" == ready ]] || fail 'Could not create the runtime Secret. Check namespace permissions and cluster connectivity.'
  fi
fi
helm upgrade --install "$release" "$chart" --namespace "$namespace" ${context[@]+"${context[@]}"} "${values[@]}" --wait --timeout 10m
