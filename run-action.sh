#!/usr/bin/env bash
set -euo pipefail
: "${GITHUB_WORKSPACE:?missing workspace}"
: "${GITHUB_ACTION_PATH:?missing action path}"
: "${GHOST_MANIFEST:?missing manifest}"
root="$(realpath -- "$GITHUB_WORKSPACE")"
if [[ "$GHOST_MANIFEST" = /* ]]; then
    candidate="$GHOST_MANIFEST"
else
    candidate="$root/$GHOST_MANIFEST"
fi
if ! manifest="$(realpath -- "$candidate")" ||
    [[ "$manifest" != "$root/"* || ! -f "$manifest" ]]; then
    echo 'Manifest must be a regular file inside the workspace.' >&2
    exit 2
fi
exec python3 "$GITHUB_ACTION_PATH/ghost_success.py" -- "$manifest"
