# Hermes Runtime Homologation

- Status: Core runtime, Gemini turn, cancellation, restart, and container isolation verified; approvals and active-execution recovery remain unverified
- Scope: Optional Hermes Agent Compose profile, real HTTP Runs API adapter, homologation tests, and evidence classification
- Related: `openspec/changes/add-hermes-runtime-homologation-environment/`, `src/specductor/integration/orchestration.py`

## Purpose

Records the environment, adapter, test commands, and evidence required before the
Control Plane depends on a Hermes Agent capability. A capability is `verified`
only after it has been exercised against the pinned runtime. Documentation
claims and mock HTTP tests are not runtime homologation evidence.

## Pinned runtime

- Runtime: `hermes-agent`
- Version: `v1.0.2`
- Image: `nousresearch/hermes-agent:v1.0.2`
- Digest: `sha256:08cb9e4a747055943ab6e7d9c3940c1a622cd032e7bf2f0c63cf9afcb080158a`
- Upstream commit: `750c82d8c6ea29fe0d431cd71d4baef86692eb64`
- Upstream source: `NousResearch/hermes-agent`

The Compose service is optional, appears only under the `hermes` profile, and
uses the digest-pinned image. The default PostgreSQL/RabbitMQ environment does
not include or require Hermes.

## Environment

The `hermes` service runs `gateway run` with:

- API server enabled on container port `8642`;
- a loopback-only published host port from `HERMES_API_PORT` (default `8642`);
- `API_SERVER_KEY` supplied externally, never committed;
- optional model/provider placeholders from `HERMES_MODEL` plus the
  provider-specific key (`OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`,
  `GEMINI_API_KEY`, or `GOOGLE_API_KEY`); provider/model selection itself lives
  in Hermes config, not in a generic platform key;
- a named data volume `specductor-hermes-data` at `/opt/data`;
- a dedicated `specductor-hermes-bridge` network with no PostgreSQL or RabbitMQ
  attachment;
- no Docker socket and no unrestricted host mount;
- resource limits, a PID limit, and `no-new-privileges`;
- a `/health` Compose health check for container/application availability.

Preparation:

```sh
cp .env.example .env
# Set API_SERVER_KEY (or TEST_HERMES_API_KEY) and provider credentials in .env.
make hermes-up
make hermes-ready
```

`make hermes-up` fails before starting when the API key is missing or shorter
than 16 characters. `TEST_HERMES_API_KEY` is accepted as the startup fallback
when `API_SERVER_KEY` is not set. Provider credentials are required for real
turns and are checked by `make hermes-test`; they are not required merely to
start the API server. `TEST_HERMES_PROVIDER_KEY` is a test-gate value and is not
automatically mapped to `OPENROUTER_API_KEY`. Starting the container is not
treated as runtime readiness.

Readiness distinguishes:

- container running;
- basic `/health` application health;
- authenticated `/health/detailed` readiness;
- authenticated `/v1/capabilities` with required run features.

Cleanup:

```sh
make hermes-down
```

The named data volume is preserved. Removing the volume is a separate explicit
operator action.

`make hermes-up` removes only the existing Hermes container before recreating
it. This avoids a Docker Compose v1.29.2 `KeyError: 'ContainerConfig'` failure
when an existing container is recreated against a newer Docker daemon. Named
volumes are preserved.

## Provider selection

Provider credentials are provider-specific. `OPENROUTER_API_KEY` is only for
OpenRouter; it is not a generic provider key. Keys are read from the runtime
Hermes home at `/opt/data/.env`, and the provider/model selection lives in
`/opt/data/config.yaml`.

DeepSeek example:

```dotenv
DEEPSEEK_API_KEY=...
```

```yaml
model:
  provider: deepseek
  default: deepseek-chat
  base_url: ""
  api_mode: chat_completions
```

Gemini example:

```dotenv
GEMINI_API_KEY=...
# GOOGLE_API_KEY is also accepted by Hermes for a Gemini API key.
```

```yaml
model:
  provider: gemini
  default: gemini-3.5-flash-lite
  base_url: ""
  api_mode: chat_completions
```

Use the Hermes model picker for the exact model IDs available in the pinned
runtime. The command uses the Docker daemon selected by the current user and
does not require host root:

```sh
docker-compose --profile hermes exec hermes hermes model
```

Provider-specific keys are passed into the container by Compose. A key named
`TEST_HERMES_PROVIDER_KEY` is a test gate only and is not sent to the runtime.

## Adapter

`HermesApiAdapter` implements the existing `OrchestrationPort`:

- `POST /v1/runs` with a stable `Idempotency-Key` derived from execution and
  attempt; acceptance requires a returned `run_id`;
- `GET /v1/runs/{run_id}` status;
- `GET /v1/runs/{run_id}/events` SSE parsing;
- `POST /v1/runs/{run_id}/stop` cancellation;
- authenticated readiness and capability discovery;
- `POST /v1/runs/{run_id}/approval` only behind verified approval capability.

The adapter returns a runtime reference only after the runtime returns a run
identifier. HTTP errors are explicit and redacted. The adapter does not persist
execution state, authorize operations, decide approvals, or own timeout policy.
It never gives Hermes direct PostgreSQL or RabbitMQ access.

Approval requests are runtime-initiated. Platform-to-runtime approval response
mapping remains unverified and is disabled in the default homologation record.
Platform-to-runtime event delivery and approval initiation are also not claimed.

## Messaging boundary

Hermes is reached only through the Control Plane's Hermes adapter. Hermes does
not speak RabbitMQ and has no PostgreSQL access. The existing messaging-backed
command and event paths remain Control Plane owned; the adapter's runtime
reference is persisted by the execution command path and is reusable after a
Control Plane restart.

## Commands and failure behavior

```sh
make hermes-test        # fails fast unless runtime URL, API key, and provider key are set
make hermes-test-skip   # skips the group when the runtime is absent
make hermes-ready       # health + detailed readiness + capabilities
make hermes-logs
make hermes-down
```

`make hermes-test` sets the actual-runtime requirement and does not report
success when Hermes is missing. The standard suite skips the `hermes` group and
does not claim homologation.

## Evidence dimensions

Three dimensions are reported separately:

| Dimension | Evidence |
| --- | --- |
| Control Plane contract | Unit and PostgreSQL tests for execution state, messaging, cancellation, timeout authority, and evidence |
| Adapter behavior | Mock HTTP tests for request/response mapping, idempotency, errors, SSE parsing, capability detection, and fail-closed gating |
| Actual Hermes runtime | `tests/integration/test_hermes_homologation.py`, run only by `make hermes-test` |

## Capability evidence

| Capability | Result | Evidence / limitation |
| --- | --- | --- |
| Protocol compatibility | Verified | Pinned runtime `/health`, `/health/detailed`, and `/v1/capabilities` responded through the adapter. |
| Authentication | Verified | Valid bearer key accepted; invalid bearer key returned HTTP 401 and an explicit adapter error. |
| Session behavior | Partially verified | Runtime returned a run identifier correlated to execution and attempt; session resumption/continuity not exercised. |
| Dispatch | Verified | Gemini-backed `POST /v1/runs` returned `run_id`; idempotent replay returned the same reference; the completed run returned `HERMES`. |
| Event delivery | Verified for completion/failure | SSE `message.delta` and `run.completed` were parsed and translated; `run.failed` was observed during provider-model troubleshooting. Duplicate/delayed/malformed resilience is covered by Control Plane tests. |
| Cancellation | Verified | An active `sleep` run accepted stop and reached terminal `cancelled` with no further turn output. |
| Approvals / clarifications | Unverified | Runtime features are advertised, but platform request/response mapping remains disabled; no approval exchange was run. |
| Recovery | Partially verified | Hermes restarted and the runtime group passed afterward; restart during an active execution and uncertain-outcome replay remain unverified. |
| Isolation | Verified | Container has only the `specductor-hermes-data` volume, only `specductor-hermes-bridge`, `no-new-privileges`, and no Docker socket. `docker top` shows the Hermes gateway and supervisors running as UID 10000; only the s6 init/supervision parents run as the container's root user. Host root is not involved. |
| Credential redaction | Verified for adapter and startup logs | Adapter errors use bounded redaction; startup logs contained no credential values. Runtime workload logs were not exhaustively inspected. |
| Timeout authority | Verified | Control Plane deadline evaluation interrupted the execution and dispatched runtime stop; the actual Hermes run reached terminal `cancelled`. |

## Actual-runtime test group

`tests/integration/test_hermes_homologation.py` covers:

- communication, bearer authentication, readiness, capabilities;
- invalid-credential rejection and connection failure;
- dispatch with a real run identifier and idempotent replay;
- status and SSE event access and translation;
- cancellation attempt and terminal-status observation;
- Control Plane timeout evaluation followed by actual runtime stop;
- approval capability remaining unverified.

Observed on 2026-12-11 with Gemini:

```text
make hermes-ready
{"health": "ok", "model": "gemini-3.5-flash-lite", "readiness": "ok", "runtime": "hermes-agent"}

make hermes-test
8 passed, 304 deselected
```

Successful turn:

```text
Provider: gemini
Model: gemini-3.5-flash-lite
Run status: completed
Output: HERMES
```

Cancellation:

```text
Initial status: queued
Stop request: accepted
Observed status: running -> cancelled
Terminal output: Stopped before this turn started.
```

Control Plane timeout:

```text
Persisted deadline expired
Control Plane execution state: interrupted
Runtime stop command dispatched
Actual Hermes run status: cancelled
```

An earlier `gemini-2.5-flash` attempt returned Gemini HTTP 404 because that model
is no longer available to new users. Switching to `gemini-3.5-flash-lite`
resolved it. Provider/model selection is in Hermes config, not in the platform
dispatch contract.

Hermes restart was exercised with `docker-compose restart hermes`. Readiness
returned `degraded` immediately after restart, then the homologation group passed
(`7 passed`). Control Plane restart, communication failure, duplicate delivery,
lost acknowledgement, and uncertain-outcome reconciliation are covered by the
Control Plane test suite.

Non-cooperation, restart during an active execution, approvals, and exhaustive
runtime workload log inspection remain unverified.

The group is skipped unless `TEST_HERMES_URL`, `TEST_HERMES_API_KEY`, and
`TEST_HERMES_PROVIDER_KEY` are set. `make hermes-test` fails fast instead of
reporting a skip as success.

## Container isolation evidence

```text
docker inspect:
  User: root (image entrypoint starts as the container root user)
  SecurityOpt: ["no-new-privileges:true"]
  Mounts: specductor_specductor-hermes-data -> /opt/data only
  Networks: specductor_specductor-hermes-bridge only

docker top:
  gateway process: UID 10000
  profile supervisors: UID 10000
  s6 init/supervision parents: UID 0 (container root)

docker socket check:
  no-docker-socket
```

The Hermes application and gateway processes run as UID 10000. The container's
root identity is limited to the s6 init/supervision parents needed to bootstrap
and drop privileges; it is not host root. Under Docker Rootless, container UID 0
maps to an unprivileged subordinate UID on the host. No PostgreSQL or RabbitMQ
network exists for this container.

## Separate RabbitMQ evidence

RabbitMQ transport validation is recorded independently in
`docs/misc/rabbitmq-validation.md`. RabbitMQ success is not Hermes homologation
evidence, and Hermes homologation is not RabbitMQ validation evidence.

## Follow-ups

1. Exercise restart during an active execution and non-cooperation.
2. Exercise approval/clarification support and only then enable the approval
   capability.
3. Update this record and the in-code homologation capability entries only with
   reproducible actual-runtime evidence.
