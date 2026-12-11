# Proposal

## Why

Cancellation and timeout currently persist a local outcome without attempting runtime termination, timeout windows are never evaluated, and reconciliation cannot detect missing runtime responses because a session row always exists. This is **HIGH-06** and **MEDIUM-02**.

## What Changes

- Create durable, authorized cancellation commands and runtime termination attempts.
- Record cancellation request and outcome distinctly while keeping Control Plane authority.
- Evaluate and enforce execution timeouts through a scheduler or reconciliation path.
- Detect missing expected runtime responses using expected windows or progress indicators.
- Reconcile uncertain outcomes when the runtime is unavailable or non-cooperative.
- Add tests for cancellation propagation, timeout enforcement, missing responses, and uncertain recovery.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `execution-lifecycle`: Adds durable cancellation, timeout enforcement, expected-response tracking, and missing-response reconciliation.

## Impact

Affected code: execution application service, cancellation/outbox paths, reconciliation, adapter interface, tests. Depends on `enforce-trusted-execution-authorization`, `enforce-concurrency-safe-execution-state`, `enforce-fail-closed-runtime-dispatch`, `complete-messaging-backed-orchestration`, `add-local-rabbitmq-messaging-infrastructure`, and `add-hermes-runtime-homologation-environment` for actual runtime evidence. Blocks archiving `add-control-plane-orchestration`: yes.
