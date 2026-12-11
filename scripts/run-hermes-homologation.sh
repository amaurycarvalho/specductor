#!/bin/sh
set -eu

: "${TEST_HERMES_URL:?TEST_HERMES_URL is required}"
: "${TEST_HERMES_API_KEY:?TEST_HERMES_API_KEY is required}"

provider_key="${DEEPSEEK_API_KEY:-${GEMINI_API_KEY:-${GOOGLE_API_KEY:-${OPENROUTER_API_KEY:-${TEST_HERMES_PROVIDER_KEY:-}}}}}"
if [ -z "$provider_key" ]; then
    echo "No Hermes provider key is configured." >&2
    echo "Set one of DEEPSEEK_API_KEY, GEMINI_API_KEY, GOOGLE_API_KEY, OPENROUTER_API_KEY, or TEST_HERMES_PROVIDER_KEY." >&2
    exit 1
fi

exec uv run pytest -m hermes "$@"
