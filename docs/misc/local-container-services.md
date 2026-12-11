# Local Container Services Setup

- Status: Active
- Scope: Local PostgreSQL, RabbitMQ, and optional Hermes containers
- Related: `docker-compose.yml`, `.env.example`, `Makefile`, `docs/misc/rabbitmq-validation.md`, `docs/misc/hermes-homologation.md`

## Purpose

This guide explains how to configure and verify the local container services used
by SpecDuctor:

- PostgreSQL for authoritative Control Plane state and integration tests.
- RabbitMQ for the platform messaging transport.
- Hermes Agent as the optional orchestration runtime used for actual-runtime
  homologation.

It is a setup and operations guide. Broker evidence belongs to
`docs/misc/rabbitmq-validation.md`; Hermes capability evidence belongs to
`docs/misc/hermes-homologation.md`.

PostgreSQL and RabbitMQ are part of the default local services. Hermes is
optional and runs only under the `hermes` Compose profile. Containers publish
only loopback host ports, and Hermes is isolated from PostgreSQL and RabbitMQ.

The Compose services are designed to run under Docker Rootless as well as
conventional Docker Engine or Docker Desktop. They do not require host root
privileges, `sudo`, membership in the `docker` group, privileged containers,
Docker socket mounts, host-specific UID/GID values, or privileged ports.
Runtime verification on a rootless daemon has not yet been recorded; the
validation sequence is in section 8.

## Prerequisites

- Linux, Windows, or macOS with a Docker-compatible runtime and Docker Compose.
- A running Docker daemon that the current user can reach.
- The repository checked out locally.
- `make`, `uv`, and Python for migrations and tests.
- Enough local disk for the named volumes.

### Docker runtime prerequisites

SpecDuctor uses the daemon selected by the Docker CLI. The project cannot grant
access to that daemon; it only avoids requiring more privilege than the daemon
already needs.

| Host setup | What the current user needs | Notes |
| --- | --- | --- |
| Linux Docker Rootless | A running rootless user daemon and either `DOCKER_HOST=unix://$XDG_RUNTIME_DIR/docker.sock` or a Compose version that honors Docker contexts | No host root and no `docker` group. Requires subordinate UID/GID mappings. Resource limits need cgroup v2 with systemd user delegation. |
| Linux rootful Docker Engine | Access to the Docker socket through an ACL or the `docker` group | Membership in `docker` is effectively root-equivalent on the host. Prefer Docker Rootless when that access is not intended. |
| Docker Desktop (Windows or macOS) | Docker Desktop running and the `docker` CLI in `PATH` | Containers run in a user-owned Linux VM. There is no Linux host root or `docker` group to manage. |

The repository does not require `docker` group membership. A rootful daemon can
also grant socket access through an ACL, but such access remains
root-equivalent; Docker Rootless is the way to run without that host privilege.

A rootful daemon and a rootless daemon use separate storage roots. Named volumes
created under one are not visible to the other, so choose one daemon for a local
dataset and back up before switching.

For Linux Docker Rootless, select the rootless daemon in the shell before
running any target. With Docker Compose v2, a rootless context works:

```sh
docker context use rootless
make COMPOSE="docker compose" messaging-up
```

With Docker Compose v1 (including 1.29.2), export the rootless socket
explicitly because Compose v1 does not reliably follow Docker CLI contexts:

```sh
export DOCKER_HOST="unix://${XDG_RUNTIME_DIR}/docker.sock"
docker info
make messaging-up
```

If Docker reports a permission error, fix daemon access or select the rootless
daemon. Do not run project targets through `sudo`: that would use the root
daemon instead of the current user's rootless daemon.

The Makefile uses `docker-compose` by default and does not hard-code a socket
path. To use the Docker Compose v2 plugin instead:

```sh
make COMPOSE="docker compose" messaging-up
```

Docker Compose v1.29.2 does not support `up --wait`. Use the service-specific
targets in this guide (`make messaging-up` and `make hermes-up`), which start
containers with `up -d` and poll readiness explicitly.

## 1. Prepare the environment file

Create an untracked local environment file from the example:

```sh
cp .env.example .env
```

Edit `.env` and replace every placeholder credential with a local, non-production
value. Never commit `.env`, real credentials, or client data.

At minimum, set the RabbitMQ values used by Compose:

```dotenv
RABBITMQ_DEFAULT_USER=change-me-admin
RABBITMQ_DEFAULT_PASS=change-me-admin-password
RABBITMQ_VHOST=specductor
RABBITMQ_APP_USER=specductor-messaging
RABBITMQ_APP_PASSWORD=change-me-app-password
TEST_RABBITMQ_URL=amqp://specductor-messaging:change-me-app-password@127.0.0.1:5672/specductor
```

The PostgreSQL service in the repository Compose file uses local development
defaults:

```text
user: specductor
password: specductor
database: specductor
host: 127.0.0.1
port: 5432
```

These defaults are for local development only. Do not reuse them for shared or
production deployments. The PostgreSQL host port is published on `127.0.0.1`
only. Docker Rootless forwards it through the current user's network namespace.

Validate the resolved Compose configuration before starting services:

```sh
make compose-config
```

## 2. Configure PostgreSQL

### Start PostgreSQL

To start PostgreSQL together with RabbitMQ and initialize the broker:

```sh
make messaging-up
```

To start only the PostgreSQL container:

```sh
docker-compose up -d postgres
docker-compose ps postgres
```

`make messaging-up` starts both services, waits for RabbitMQ, and creates the
least-privilege RabbitMQ application user. PostgreSQL and RabbitMQ use named
volumes, so stopping or recreating containers does not delete their data.

### Apply migrations

The default host connection string in `.env.example` is:

```dotenv
DATABASE_URL=postgresql+psycopg://specductor:specductor@localhost:5432/specductor
```

The host migration targets read `DATABASE_URL` from the shell; they do not load
`.env` automatically. Export it before running them:

```sh
set -a
. ./.env
set +a
make migrate
```

Alternatively, pass it for a single command:

```sh
DATABASE_URL='postgresql+psycopg://specductor:specductor@127.0.0.1:5432/specductor' make migrate
```

Verify the schema matches the current models:

```sh
make migration-check
```

`make migration-check` expects an empty or already-migrated database.

### Verify PostgreSQL

Check container health:

```sh
docker-compose ps postgres
```

Open a psql shell:

```sh
make db-shell
```

Or run psql directly:

```sh
docker-compose exec postgres psql -U specductor -d specductor
```

A quick connectivity check from the host:

```sh
uv run python -c "import psycopg; psycopg.connect('postgresql://specductor:specductor@127.0.0.1:5432/specductor').close()"
```

Integration tests use `TEST_DATABASE_URL` when it is set; otherwise the test
suite starts a bundled PostgreSQL server. The database named in
`TEST_DATABASE_URL` must already exist because the tests create a unique test
database from that connection.

### Stop PostgreSQL

Stop PostgreSQL and RabbitMQ while keeping their volumes:

```sh
make messaging-down
```

To stop only PostgreSQL:

```sh
docker-compose stop postgres
```

Deleting volumes is destructive and requires explicit confirmation:

```sh
make compose-reset CONFIRM=1
```

## 3. Configure RabbitMQ

RabbitMQ is transport only. PostgreSQL remains authoritative for execution,
authorization, approval, and audit state.

### Required environment values

Compose requires these values and fails fast when they are missing:

```dotenv
RABBITMQ_DEFAULT_USER=change-me-admin
RABBITMQ_DEFAULT_PASS=change-me-admin-password
RABBITMQ_VHOST=specductor
RABBITMQ_APP_USER=specductor-messaging
RABBITMQ_APP_PASSWORD=change-me-app-password
```

`make rabbitmq-init` creates the vhost and the application user, sets its
password, and grants permissions only on `specductor.*` resources in that
vhost. The administrator account is for local management only; application
tests use the application account.

### Start RabbitMQ and initialize users

```sh
make messaging-up
```

The target starts PostgreSQL and RabbitMQ, waits for broker health, and then
runs the user initialization script. It removes only the existing RabbitMQ
container before recreation, preserving the named volume. This also avoids a
Docker Compose v1.29.2 `ContainerConfig` recreation failure.

If credentials changed after the container started, rerun:

```sh
make rabbitmq-init
```

### Verify RabbitMQ

Check status:

```sh
make messaging-ps
```

Open the management UI at `http://127.0.0.1:15672` using the administrator
credentials from `.env`.

The AMQP endpoint is available only on `127.0.0.1:5672`.

Set the test connection to the application user, not the administrator:

```dotenv
TEST_RABBITMQ_URL=amqp://specductor-messaging:change-me-app-password@127.0.0.1:5672/specductor
```

Run the real-broker integration group:

```sh
make rabbitmq-test
```

This command fails clearly when the broker or test URL is unavailable. To run
the group while allowing a skip when the broker is absent:

```sh
make rabbitmq-test-skip
```

Verify a fresh disposable volume, permissions, health, and restart behavior:

```sh
make rabbitmq-volume-test
```

The disposable-volume test creates and removes only its own container and
volume. It checks the cookie owner and PID 1 identity inside the container, so
the same assertions apply to rootful and rootless daemons. With Docker Rootless,
the host-side files are owned by the user's subordinate UID mapping while the
container still sees `rabbitmq` UID 999.

Follow logs:

```sh
make rabbitmq-logs
```

### Stop RabbitMQ

```sh
make messaging-down
```

The named RabbitMQ volume is preserved. See
`docs/misc/rabbitmq-validation.md` for topology, retry, dead-letter, cookie, and
restart evidence.

## 4. Configure Hermes

Hermes is optional. It runs under the `hermes` Compose profile, on a dedicated
bridge network, with a dedicated data volume and without access to PostgreSQL,
RabbitMQ, or the Docker socket.

### Required environment values

Set an API server key of at least 16 characters. `make hermes-up` accepts
`TEST_HERMES_API_KEY` as a startup fallback when `API_SERVER_KEY` is absent:

```dotenv
API_SERVER_KEY=change-me-hermes-api-key
TEST_HERMES_API_KEY=change-me-hermes-api-key
TEST_HERMES_URL=http://127.0.0.1:8642
HERMES_API_PORT=8642
```

Set one provider-specific key and a matching model name:

```dotenv
HERMES_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=change-me-gemini-key
GOOGLE_API_KEY=change-me-gemini-key
```

Or use DeepSeek:

```dotenv
HERMES_MODEL=deepseek-chat
DEEPSEEK_API_KEY=change-me-deepseek-key
```

Or use OpenRouter:

```dotenv
HERMES_MODEL=openrouter/example-model
OPENROUTER_API_KEY=change-me-openrouter-key
```

Provider keys are provider-specific. `OPENROUTER_API_KEY` is not a generic key.
`HERMES_MODEL` sets the model name advertised by the API server; it does not
replace the provider/model selection inside Hermes.

### Start Hermes

```sh
make hermes-up
```

The target:

- loads `.env`;
- uses `API_SERVER_KEY`, falling back to `TEST_HERMES_API_KEY`;
- rejects a missing or short API key before starting;
- removes only the existing Hermes container;
- starts the `hermes` profile with `up -d`;
- polls health, detailed readiness, and run capabilities.

The Hermes runtime home is the named volume
`specductor-hermes-data`, mounted at `/opt/data` inside the container.
`HERMES_UID` and `HERMES_GID` are container identities, not host identities;
leave the defaults unless the pinned image requires a different container
identity.

### Select the provider and model inside the container

Use the Hermes model picker:

```sh
docker-compose --profile hermes exec hermes hermes model
```

The selection is stored in the Hermes data volume as `/opt/data/config.yaml`.
The matching provider key must be present in `.env` so Compose passes it into the
container. Inspect the current configuration with:

```sh
docker-compose --profile hermes exec hermes sh -c 'cat /opt/data/config.yaml'
```

Do not put provider keys directly in `config.yaml`; keep them in the untracked
`.env` and let Compose supply them.

### Verify Hermes

Check health, authenticated readiness, and required run capabilities:

```sh
make hermes-ready
```

A successful check reports the runtime, readiness, and advertised model, for
example:

```json
{"health":"ok","model":"gemini-3.5-flash-lite","readiness":"ok","runtime":"hermes-agent"}
```

Run the actual-runtime homologation group:

```sh
make hermes-test
```

This command requires the runtime URL, API key, and a provider key. It fails
fast instead of reporting success when Hermes is unavailable. To allow a skip
when the runtime is absent:

```sh
make hermes-test-skip
```

Follow logs:

```sh
make hermes-logs
```

### Stop Hermes

```sh
make hermes-down
```

The named Hermes data volume is preserved. See
`docs/misc/hermes-homologation.md` for provider examples, capability status,
isolation evidence, and known limitations.

## 5. Run the combined local workflow

A typical first-time local setup is:

```sh
cp .env.example .env
# Edit .env with local-only credentials and provider keys.

make compose-config
make messaging-up
make migrate
make rabbitmq-test

make hermes-up
make hermes-ready
make hermes-test
```

Startup order matters because RabbitMQ user initialization depends on the
broker being healthy, and Hermes homologation depends on a real provider key.
Hermes does not need PostgreSQL or RabbitMQ access.

## 6. Cleanup

Stop services while keeping all named volumes:

```sh
make messaging-down
make hermes-down
```

Stop every service defined by the Compose file:

```sh
make compose-down
```

Delete all local service volumes:

```sh
make compose-reset CONFIRM=1
```

`make compose-reset` is destructive. It deletes the PostgreSQL, RabbitMQ, and
Hermes volumes, including local data and the Hermes provider/model selection.

## 7. Troubleshooting

| Symptom | Check |
| --- | --- |
| Compose reports a missing `RABBITMQ_*` value | Set every required RabbitMQ value in `.env`. |
| `make rabbitmq-test` fails immediately | Set `TEST_RABBITMQ_URL`, use the application user and vhost, and run `make messaging-up`. |
| RabbitMQ health fails on a fresh volume | Run `make rabbitmq-volume-test`; custom commands must execute as the `rabbitmq` user. |
| RabbitMQ container recreation fails with `ContainerConfig` | Use `make messaging-up` or `make hermes-up`; they remove only the target container first. |
| `make compose-up` fails on `--wait` | Compose v1.29.2 does not support it; use the service-specific targets. |
| Docker reports `permission denied` for the daemon socket | The current user cannot reach the selected daemon. Start the Docker Rootless user service and set `DOCKER_HOST`, configure rootful socket access, or start Docker Desktop. Do not run project targets through `sudo`. |
| Docker Rootless ignores the selected context | Compose v1.29.2 does not reliably follow Docker CLI contexts. Export `DOCKER_HOST` or use `COMPOSE="docker compose"`. |
| Rootless resource limits fail | Enable cgroup v2 and systemd user delegation. Keep the limits instead of removing them. |
| PostgreSQL connection refused | Check `docker-compose ps postgres`, the loopback published `5432` port, and `DATABASE_URL`. |
| `make hermes-up` rejects the API key | `API_SERVER_KEY` or `TEST_HERMES_API_KEY` must be present and at least 16 characters. |
| Hermes is ready but `make hermes-test` fails fast | Set a provider key such as `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `DEEPSEEK_API_KEY`, or `OPENROUTER_API_KEY`. |
| Hermes uses the wrong model | Select it with `hermes model`; `HERMES_MODEL` only advertises the API model name. |
| A port is already in use | Stop the conflicting local service or change the loopback port mapping. |

Use `docker-compose logs <service>` or the Make log targets for details. Do not
paste credentials, full message payloads, or client data into logs or issues.

## 8. Validate Docker Rootless

Run this sequence against the rootless user daemon, not a rootful daemon:

```sh
docker info
docker-compose version
make compose-config
make messaging-up
make messaging-ps
make rabbitmq-volume-test
make rabbitmq-test
docker-compose restart postgres rabbitmq
make messaging-ps
# Wait until both services report healthy, then rerun the broker tests.
make rabbitmq-test
make quality-gate
```

`make rabbitmq-volume-test` checks fresh-volume cookie ownership, PID 1
identity, health, restart, and persistence without touching existing volumes.
`make rabbitmq-test` requires `TEST_RABBITMQ_URL`. `make hermes-up`,
`make hermes-ready`, and `make hermes-test` extend the same validation to the
optional runtime when provider credentials are available.

Record whether cgroup v2 and systemd user delegation were active, whether the
declared resource limits applied, and whether volume data survived restart. Do
not remove limits or switch to privileged containers to make the validation
pass.
