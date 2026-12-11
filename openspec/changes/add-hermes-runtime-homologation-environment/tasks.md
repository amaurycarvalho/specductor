# Tasks

## 1. Hermes environment

- [x] 1.1 Add the optional `hermes` Compose profile pinned to the verified image digest, with `gateway run`, a named data volume, dedicated network, resource limits, and a loopback-only API port; verify the default environment remains Hermes-free.
- [x] 1.2 Configure `API_SERVER_ENABLED=true`, container-reachable binding, and an external `API_SERVER_KEY`; verify the runtime starts without a committed secret.
- [x] 1.3 Add provider/model placeholders for real turns and a fail-fast homologation check; verify missing configuration does not produce a homologation claim.
- [x] 1.4 Verify no Docker socket, no unrestricted host mount, no PostgreSQL/RabbitMQ access, and non-root runtime behavior; record any verified limitation.
- [x] 1.5 Add readiness checks using `/health`, `/health/detailed`, and `/v1/capabilities`; verify container running is distinguished from runtime ready.
- [x] 1.6 Document provenance, version/digest, startup, secrets, network isolation, readiness, limitations, and cleanup.

## 2. Real Hermes adapter

- [x] 2.1 Add the HTTP/SSE client dependency and verify it installs through `uv`.
- [x] 2.2 Implement the real adapter using Runs submission, status, SSE events, stop, approval/clarification where supported, capabilities, and readiness; verify success requires a runtime run identifier.
- [x] 2.3 Gate adapter behavior on the homologation record and verify unverified capabilities fail closed.
- [x] 2.4 Verify the existing execution command path persists the runtime reference; verify cancellation and status can use it after a new service instance.
- [x] 2.5 Add unit tests for request/response mapping, error mapping, event translation, capability detection, and unsupported capabilities.

## 3. Hermes homologation tests

- [x] 3.1 Add a `hermes` pytest marker and explicit command that fails fast when runtime URL, API key, or provider configuration is missing.
- [x] 3.2 Test communication, bearer authentication, readiness, capabilities, connection failure, and Control Plane operation while Hermes is unavailable.
- [x] 3.3 Test dispatch, idempotency, run/session correlation, identifier preservation, and explicit failure without false acceptance.
- [x] 3.4 Test status and SSE event translation, duplicate/delayed/out-of-order/stale events, malformed events, and persisted outcomes.
- [x] 3.5 Test cancellation propagation, observed runtime behavior, non-cooperation, timeout authority, and eventual outcome.
- [x] 3.6 Investigate and, only if verified, test approvals and clarifications; otherwise record unsupported/unverified and verify no false claim.
- [x] 3.7 Test Hermes restart, Control Plane restart, communication failure, lost acknowledgement, duplicate notification, and uncertain outcome reconciliation.
- [x] 3.8 Test runtime permissions, credential redaction, no unauthorized project access, untrusted content handling, and no unrestricted host/Docker privileges.

## 4. Evidence and commands

- [x] 4.1 Update `docs/misc/hermes-homologation.md` with per-capability evidence, version/digest, test references, assumptions, result classification, limitations, and follow-ups; keep Control Plane, adapter, and runtime dimensions separate.
- [x] 4.2 Update documentation ownership and add separate RabbitMQ/Hermes evidence sections; verify results are independently reported.
- [x] 4.3 Add Make targets/scripts for starting the Hermes profile, running homologation tests, interpreting skipped/failed/verified results, and cleanup; verify missing Hermes does not report success.
- [x] 4.4 Run the standard suite without Hermes and verify it passes without claiming homologation.
- [x] 4.5 Run the actual-runtime homologation group and record every result; verify unexercised capabilities remain unverified.
- [x] 4.6 Run strict OpenSpec validation for this change.
