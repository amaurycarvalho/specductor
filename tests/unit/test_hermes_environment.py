from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def compose_text() -> str:
    return (ROOT / "docker-compose.yml").read_text(encoding="utf-8")


def test_hermes_service_is_optional_and_pinned() -> None:
    compose = compose_text()
    assert 'profiles: ["hermes"]' in compose
    assert (
        "nousresearch/hermes-agent:v1.0.2@sha256:"
        "08cb9e4a747055943ab6e7d9c3940c1a622cd032e7bf2f0c63cf9afcb080158a"
    ) in compose
    assert 'command: ["gateway", "run"]' in compose
    assert "specductor-hermes-data:/opt/data" in compose
    assert "specductor-hermes-bridge" in compose
    assert '"127.0.0.1:${HERMES_API_PORT:-8642}:8642"' in compose


def test_hermes_service_has_external_configuration_and_no_privileged_mounts() -> None:
    compose = compose_text()
    assert 'API_SERVER_ENABLED: "true"' in compose
    assert "API_SERVER_HOST: 0.0.0.0" in compose
    assert "API_SERVER_KEY: ${API_SERVER_KEY:-}" in compose
    assert "OPENROUTER_API_KEY: ${OPENROUTER_API_KEY:-}" in compose
    assert "no-new-privileges:true" in compose
    assert "/var/run/docker.sock" not in compose
    hermes_block = compose.split("  hermes:", 1)[1].split("\nvolumes:", 1)[0]
    assert "specductor-messaging-bridge" not in hermes_block
    assert "postgres" not in hermes_block
    assert "rabbitmq" not in hermes_block


def test_hermes_environment_example_uses_placeholders_only() -> None:
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    for name in (
        "API_SERVER_KEY",
        "HERMES_MODEL",
        "OPENROUTER_API_KEY",
        "TEST_HERMES_URL",
        "TEST_HERMES_API_KEY",
        "TEST_HERMES_PROVIDER_KEY",
    ):
        assert f"# {name}=" in example or f"{name}=" in example


def test_hermes_scripts_and_make_targets_exist_and_are_executable() -> None:
    for script in (
        "scripts/hermes-require-env.sh",
        "scripts/check-hermes-readiness.sh",
        "scripts/run-hermes-homologation.sh",
    ):
        path = ROOT / script
        assert path.exists()
        assert os.access(path, os.X_OK)
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    for target in (
        "hermes-up:",
        "hermes-down:",
        "hermes-ready:",
        "hermes-test:",
        "hermes-test-skip:",
    ):
        assert target in makefile
    assert "COMPOSE_DEFAULT_SERVICES ?= postgres rabbitmq" in makefile
    assert "$(COMPOSE) up -d --wait $(if $(S),$(S),$(COMPOSE_DEFAULT_SERVICES))" in makefile
    hermes_up = makefile.split("hermes-up:", 1)[1].split("\n\n", 1)[0]
    assert "--wait" not in hermes_up
    assert "./scripts/check-hermes-readiness.sh" in hermes_up


def test_readiness_script_distinguishes_health_from_detailed_readiness() -> None:
    import json
    import subprocess
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:
            if self.path == "/health":
                payload = {"status": "ok"}
            elif self.headers.get("Authorization") != "Bearer test-key-0123456789":
                self.send_response(401)
                self.end_headers()
                return
            elif self.path == "/health/detailed":
                payload = {"status": "ready", "readiness": {"ready": True}}
            elif self.path == "/v1/capabilities":
                payload = {
                    "object": "hermes.api_server.capabilities",
                    "platform": "hermes-agent",
                    "model": "test",
                    "features": {
                        "run_submission": True,
                        "run_status": True,
                        "run_events_sse": True,
                        "run_stop": True,
                    },
                }
            else:
                self.send_response(404)
                self.end_headers()
                return
            body = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}"
        result = subprocess.run(
            [str(ROOT / "scripts/check-hermes-readiness.sh")],
            env={
                "PATH": os.environ["PATH"],
                "TEST_HERMES_URL": url,
                "TEST_HERMES_API_KEY": "test-key-0123456789",
            },
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        assert '"readiness": "ready"' in result.stdout

        missing = subprocess.run(
            [str(ROOT / "scripts/check-hermes-readiness.sh")],
            env={"PATH": os.environ["PATH"]},
            capture_output=True,
            text=True,
            check=False,
        )
        assert missing.returncode != 0
        assert "TEST_HERMES_URL" in missing.stderr
    finally:
        server.shutdown()
        server.server_close()
