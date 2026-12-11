from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_compose_publishes_only_loopback_unprivileged_ports() -> None:
    compose = read("docker-compose.yml")
    for mapping in (
        '"127.0.0.1:5432:5432"',
        '"127.0.0.1:5672:5672"',
        '"127.0.0.1:15672:15672"',
        '"127.0.0.1:${HERMES_API_PORT:-8642}:8642"',
    ):
        assert mapping in compose
    assert '"5432:5432"' not in compose
    assert "network_mode: host" not in compose


def test_compose_avoids_host_privilege_and_identity_assumptions() -> None:
    compose = read("docker-compose.yml")
    for forbidden in (
        "privileged:",
        "/var/run/docker.sock",
        "cap_add:",
        "devices:",
        "pid: host",
        "PUID",
        "PGID",
        "user: ",
    ):
        assert forbidden not in compose
    assert "entrypoint:" not in compose
    assert "HERMES_UID: ${HERMES_UID:-10000}" in compose
    assert "HERMES_GID: ${HERMES_GID:-10000}" in compose


def test_compose_uses_named_volumes_and_official_entrypoints() -> None:
    compose = read("docker-compose.yml")
    assert "specductor-postgres:/var/lib/postgresql/data" in compose
    assert "specductor-rabbitmq:/var/lib/rabbitmq" in compose
    assert "specductor-hermes-data:/opt/data" in compose
    assert "gosu rabbitmq rabbitmq-diagnostics -q ping" in compose
    assert (
        "rabbitmq:4.4.1-management@sha256:"
        "73dca939cbad888a3111f3db20800f1d30d6c66cae55339423bbfa4e7a425fb7"
    ) in compose


def test_project_commands_do_not_require_host_root() -> None:
    makefile = read("Makefile")
    assert "sudo" not in makefile
    assert makefile.count("--user rabbitmq") >= 2
    assert "rabbitmq sh /etc/specductor/init-users.sh" in makefile

    for script in (
        "scripts/verify-rabbitmq-volume.sh",
        "scripts/hermes-require-env.sh",
        "scripts/check-hermes-readiness.sh",
        "scripts/run-hermes-homologation.sh",
    ):
        assert "sudo" not in read(script)
