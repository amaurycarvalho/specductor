#!/bin/sh
set -eu

require_value() {
    name="$1"
    eval "value=\${$name:-}"
    if [ -z "$value" ]; then
        echo "Missing required Hermes homologation variable: $name" >&2
        echo "Set it in an untracked .env file; no homologation result is reported without it." >&2
        exit 1
    fi
}

require_value API_SERVER_KEY

if [ "${#API_SERVER_KEY}" -lt 16 ]; then
    echo "API_SERVER_KEY must be at least 16 characters for Hermes API server startup." >&2
    exit 1
fi
