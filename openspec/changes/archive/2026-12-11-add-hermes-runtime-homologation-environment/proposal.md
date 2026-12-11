# Proposal

## Why

The Hermes adapter is not homologated: every runtime capability is recorded as unverified, and the baseline adapter simulated successful dispatch. The fail-closed adapter change prevents false claims; this change provides the optional real Hermes environment, the real API adapter, and evidence-based homologation. It validates the architecture around Hermes without making Hermes authoritative or mandatory.

## What Changes

- Add Hermes Agent as an optional Compose profile pinned to `nousresearch/hermes-agent:v1.0.2@sha256:08cb9e4a747055943ab6e7d9c3940c1a622cd032e7bf2f0c63cf9afcb080158a`.
- Configure the Hermes API server with external secrets, non-root runtime, no Docker socket, no direct PostgreSQL/RabbitMQ access, and an isolated network.
- Do not assume Hermes speaks RabbitMQ; the Control Plane and its Hermes adapter own the messaging boundary unless actual homologation verifies a different supported integration.
- Implement the real Hermes API adapter behind the existing orchestration interface, gated by homologation capabilities.
- Exercise actual runtime communication, dispatch, sessions, events, cancellation, approvals where supported, restart/recovery, and security/isolation.
- Record evidence separately from RabbitMQ validation and from the Control Plane contract.
- Keep unverified or unsupported capabilities disabled and documented.

## Capabilities

### New Capabilities

- `hermes-homologation`: Defines the optional Hermes environment, real adapter behavior, runtime test groups, isolation constraints, and evidence classification.

### Modified Capabilities

None. Hermes remains an integration implementing the existing orchestration contract.

## Impact

Affected files: Compose profile, external environment examples, Make targets/scripts, Hermes adapter, homologation tests, and documentation. Depends on `enforce-fail-closed-runtime-dispatch`, `complete-messaging-backed-orchestration`, `enforce-trusted-execution-authorization`, `enforce-concurrency-safe-execution-state`, `enforce-execution-evidence-and-approval-governance`, `enforce-runtime-cancellation-and-reconciliation`, and `add-local-rabbitmq-messaging-infrastructure`. Does not block archiving `add-control-plane-orchestration` while unverified capabilities remain excluded; it provides follow-up runtime evidence.
