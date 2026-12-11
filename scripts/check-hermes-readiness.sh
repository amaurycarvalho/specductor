#!/bin/sh
set -eu

: "${TEST_HERMES_URL:?TEST_HERMES_URL is required}"
: "${TEST_HERMES_API_KEY:?TEST_HERMES_API_KEY is required}"

python3 - "$TEST_HERMES_URL" "$TEST_HERMES_API_KEY" <<'PY'
import http.client
import json
import sys
import urllib.error
import urllib.request

base, key = sys.argv[1].rstrip("/"), sys.argv[2]


def get(path: str, *, auth: bool) -> dict[str, object]:
    headers = {"Accept": "application/json"}
    if auth:
        headers["Authorization"] = f"Bearer {key}"
    request = urllib.request.Request(base + path, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            payload = json.load(response)
    except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException) as error:
        print(f"Hermes readiness not available yet for {path}: {type(error).__name__}", file=sys.stderr)
        raise SystemExit(1)
    if not isinstance(payload, dict):
        print(f"Hermes readiness returned a non-object for {path}", file=sys.stderr)
        raise SystemExit(1)
    return payload


health = get("/health", auth=False)
if health.get("status") != "ok":
    print("Hermes health is not ok; container availability is not application readiness", file=sys.stderr)
    raise SystemExit(1)

detailed = get("/health/detailed", auth=True)
status = str(detailed.get("status", ""))
if status in {"", "starting", "not_ready", "failed", "error"}:
    print(f"Hermes detailed readiness is not ready: {status or 'missing'}", file=sys.stderr)
    raise SystemExit(1)
if not isinstance(detailed.get("readiness"), dict):
    print("Hermes detailed readiness did not include readiness details", file=sys.stderr)
    raise SystemExit(1)

capabilities = get("/v1/capabilities", auth=True)
if capabilities.get("object") != "hermes.api_server.capabilities":
    print("Hermes capabilities document is not recognized", file=sys.stderr)
    raise SystemExit(1)

features = capabilities.get("features") or {}
required = ("run_submission", "run_status", "run_events_sse", "run_stop")
missing = [name for name in required if not isinstance(features, dict) or not features.get(name)]
if missing:
    print("Hermes is running but lacks required run capabilities: " + ", ".join(missing), file=sys.stderr)
    raise SystemExit(1)

print(json.dumps({
    "health": health.get("status"),
    "readiness": status,
    "runtime": capabilities.get("platform"),
    "model": capabilities.get("model"),
}, sort_keys=True))
PY
