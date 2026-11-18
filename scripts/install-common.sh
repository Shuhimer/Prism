# Shared by the Bash installation and local launch scripts.
# Environment files are parsed as data. Never source them or expand their values.
set +x
PRISM_ROOT=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P) || exit 1
readonly PRISM_ROOT

prism_die() {
    printf 'Prism: %s\n' "$*" >&2
    exit 1
}

prism_need() {
    command -v -- "$1" >/dev/null 2>&1 || prism_die "Required command not found: $1"
}

prism_local_image() {
    local image=${PRISM_IMAGE:-prism:local}
    [[ $image != -* && $image != *[[:space:]]* && $image != *@* && $image != *://* ]] ||
        prism_die 'PRISM_IMAGE must be a Docker image name and optional tag.'
    printf '%s\n' "$image"
}

prism_read_env_file() {
    local file=$1 line key value quote seen=' ' number=0
    [[ -f $file && -r $file ]] || prism_die 'Cannot read the file given to --env-file.'
    while IFS= read -r line || [[ -n $line ]]; do
        number=$((number + 1))
        line=${line%$'\r'}
        [[ $line =~ ^[[:blank:]]*(#|$) ]] && continue
        [[ $line =~ ^[[:blank:]]*([A-Z_][A-Z_0-9]*)=(.*)$ ]] ||
            prism_die "Expected KEY=VALUE on env-file line $number."
        key=${BASH_REMATCH[1]}
        value=${BASH_REMATCH[2]}
        case $key in
            PRISM_ROOT|PRISM_ENV_FILE) prism_die "Reserved setting on env-file line $number." ;;
            PRISM_*|DATA_VIZ_*|PYTHON|AWS_DEFAULT_REGION|AWS_ACCESS_KEY_ID|AWS_SECRET_ACCESS_KEY|AWS_SESSION_TOKEN) ;;
            *) prism_die "Unsupported setting on env-file line $number." ;;
        esac
        [[ $seen != *" $key "* ]] || prism_die "Duplicate setting on env-file line $number."
        seen+="$key "
        quote=${value:0:1}
        if [[ $quote == "'" || $quote == '"' ]]; then
            [[ ${#value} -ge 2 && ${value: -1} == "$quote" ]] ||
                prism_die "Unmatched quote on env-file line $number."
            value=${value:1:${#value}-2}
        fi
        if [[ -z ${!key+x} ]]; then
            export "$key=$value"
        fi
    done < "$file"
}

prism_parse_args() {
    local cli_mode='' cli_file='' cli_dry_run=0
    while (($#)); do
        case $1 in
            --mode|--env-file)
                [[ $# -ge 2 && -n $2 && $2 != --* ]] || prism_die "$1 requires a value."
                if [[ $1 == --mode ]]; then cli_mode=$2; else cli_file=$2; fi
                shift 2 ;;
            --dry-run) cli_dry_run=1; shift ;;
            -h|--help) prism_usage; exit 0 ;;
            *) prism_die 'Unknown argument. See --help.' ;;
        esac
    done
    if [[ -n $cli_file ]]; then
        prism_read_env_file "$cli_file"
    fi
    PRISM_ENV_FILE=$cli_file
    PRISM_INSTALL_MODE=${cli_mode:-${PRISM_INSTALL_MODE-local}}
    PRISM_INSTALL_DRY_RUN=${PRISM_INSTALL_DRY_RUN-0}
    if [[ $cli_dry_run == 1 ]]; then PRISM_INSTALL_DRY_RUN=1; fi
    case $PRISM_INSTALL_MODE in local|docker|cluster) ;; *) prism_die 'Expected installation mode local, docker, or cluster.' ;; esac
    case $PRISM_INSTALL_DRY_RUN in 0|1) ;; *) prism_die 'PRISM_INSTALL_DRY_RUN must be 0 or 1.' ;; esac
    export PRISM_INSTALL_MODE PRISM_INSTALL_DRY_RUN
}
