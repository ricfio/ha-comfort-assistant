#!/usr/bin/env bash

set -euo pipefail

usage() {
    echo "Usage: $(basename "$0") [--dry-run] [--env FILE]"
    echo
    echo "Options:"
    echo "  --env FILE   Use a specific env file (default: deploy-ha.env next to this script)"
    echo "  --dry-run    Show what would be deployed without making changes"
    echo "  -h, --help   Show this help"
}

DRY_RUN=false
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="$SCRIPT_DIR/deploy-ha.env"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --dry-run)
            DRY_RUN=true
            shift
            ;;
        --env)
            if [[ $# -lt 2 || -z "${2:-}" ]]; then
                echo "Error: --env requires a file path"
                echo
                usage
                exit 1
            fi
            ENV_FILE="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Error: unknown option: $1"
            echo
            usage
            exit 1
            ;;
    esac
done

if [[ ! -f "$ENV_FILE" ]]; then
    echo "Error: environment file not found:"
    echo "  $ENV_FILE"
    exit 1
fi

source "$ENV_FILE"

TYPE="${TYPE:-integration}"

for VAR in SOURCE TARGET; do
    if [[ -z "${!VAR:-}" ]]; then
        echo "Error: $VAR is not set in:"
        echo "  $ENV_FILE"
        exit 1
    fi
done

RSYNC_ARGS=(
    -av
    --inplace
)

case "$TYPE" in
    integration)
        if [[ ! -d "$SOURCE" ]]; then
            echo "Error: source folder not found:"
            echo "  $SOURCE"
            exit 1
        fi

        if [[ ! -d "$TARGET" ]]; then
            echo "Error: target folder not found:"
            echo "  $TARGET"
            exit 1
        fi

        RSYNC_SOURCE="${SOURCE%/}/"
        RSYNC_ARGS+=(
            --delete
            --exclude='__pycache__/'
            --exclude='*.pyc'
            --exclude='*.pyo'
        )
        ;;
    blueprint)
        if [[ ! -f "$SOURCE" ]]; then
            echo "Error: source file not found:"
            echo "  $SOURCE"
            exit 1
        fi

        case "$SOURCE" in
            *.yaml|*.yml)
                ;;
            *)
                echo "Error: blueprint must be a .yaml or .yml file:"
                echo "  $SOURCE"
                exit 1
                ;;
        esac

        if [[ ! -d "$TARGET" ]]; then
            if [[ "$DRY_RUN" == true ]]; then
                echo "Would create target folder: $TARGET"
            else
                mkdir -p "$TARGET"
            fi
        fi

        RSYNC_SOURCE="$SOURCE"
        ;;
    *)
        echo "Error: invalid TYPE: $TYPE"
        echo "  Allowed values: integration, blueprint"
        exit 1
        ;;
esac

RSYNC_TARGET="${TARGET%/}/"

echo "Deploying ($TYPE)..."
echo
echo "Source: $RSYNC_SOURCE"
echo "Target: $RSYNC_TARGET"

if [[ "$DRY_RUN" == true ]]; then
    echo "Mode: dry-run"
    RSYNC_ARGS+=(--dry-run)
fi

echo

rsync "${RSYNC_ARGS[@]}" "$RSYNC_SOURCE" "$RSYNC_TARGET"

echo
echo "Deployment completed successfully."
