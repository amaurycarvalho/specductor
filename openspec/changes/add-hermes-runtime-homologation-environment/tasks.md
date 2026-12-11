# Tasks

## 1. Hermes environment

- [ ] 1.1 Add the optional `hermes` Compose profile pinned to the verified image digest, with `gateway run`, a named data volume, dedicated network, resource limits, and a loopback-only API port; verify the default environment remains Hermes-free.
- [ ] 1.2 Configure `API_SERVER_ENABLED=true`, container-reachable binding, and an external `API_SERVER_KEY`; verify the runtime starts without a committed secret.
- [ ] 1.3 Add provider/model placeholders for real turns and a fail-fast homologation check; verify missing configuration does not produce a homologation claim.
- [ ] 1.4 Verify no Docker socket, no unrestricted host mount, no PostgreSQL/RabbitMQ access, and non-root runtime behavior; record any verified limitation.
- [ ] 1.5 Add readiness checks using `/health`, `/health/detailed`, and `/v1/capabilities`; verify container running is distinguished from runtime ready.
- [ ] 1.6 Document provenance, version/digest, startup, secrets, network isolation, readiness, limitations, and cleanup.

## 2. Real Hermes adapter

- [ ] 2.1 Add the HTTP/SSE client dependency and verify it installs through `uv`.
- [ ] 2.2 Implement the real adapter using Runs submission, status, SSE events, stop, approval/clarification where supported, capabilities, and readiness; verify success requires a runtime run identifier.
- [ ] 2.3 Gate adapter behavior on the homologation record and verify unverified capabilities fail closed.
- [ ] 2.4 Verify the existing execution command path persists the runtime reference; verify cancellation and status can use it after a new service instance.
- [ ] 2.5 Add unit tests for request/response mapping, error mapping, event translation, capability detection, and unsupported capabilities.

## 3. Hermes homologation tests

- [ ] 3.1 Add a `hermes` pytest marker and explicit command that fails fast when runtime URL, API key, or provider configuration is missing.
- [ ] 3.2 Test communication, bearer authentication, readiness, capabilities, connection failure, and Control Plane operation while Hermes is unavailable.
- [ ] 3.3 Test dispatch, idempotency, run/session correlation, identifier preservation, and explicit failure without false acceptance.
- [ ] 3.4 Test status and SSE event translation, duplicate/delayed/out-of-order/stale events, malformed events, and persisted outcomes.
- [ ] 3.5 Test cancellation propagation, observed runtime behavior, non-cooperation, timeout authority, and eventual outcome.
- [ ] 3.6 Investigate and, only if verified, test approvals and clarifications; otherwise record unsupported/unverified and verify no false claim.
- [ ] 3.7 Test Hermes restart, Control Plane restart, communication failure, lost acknowledgement, duplicate notification, and uncertain outcome reconciliation.
- [ ] 3.8 Test runtime permissions, credential redaction, no unauthorized project access, untrusted content handling, and no unrestricted host/Docker privileges.

## 4. Evidence and commands

- [ ] 4.1 Update `docs/misc/hermes-homologation.md` with per-capability evidence, version/digest, test references, assumptions, result classification, limitations, and follow-ups; keep Control Plane, adapter, and runtime dimensions separate.
- [ ] 4.2 Update documentation ownership and add separate RabbitMQ/Hermes evidence sections; verify results are independently reported.
- [ ] 4.3 Add Make targets/scripts for starting the Hermes profile, running homologation tests, interpreting skipped/failed/verified results, and cleanup; verify missing Hermes does not report success.
- [ ] 4.4 Run the standard suite without Hermes and verify it passes without claiming homologation.
- [ ] 4.5 Run the actual-runtime homologation group and record every result; verify unexercised capabilities remain unverified.
- [ ] 4.6 Run strict OpenSpec validation for this change.
