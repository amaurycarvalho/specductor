# Design

## Context

The archived `add-audit-trail` change established append-only audit, actor attribution, correlation and idempotency, transactional audit consistency, and incident handling. See `openspec/changes/archive/2026-12-10-add-audit-trail/design.md` Decisions 5, 7, 9, and 10. Its normative specification says an unwritable required audit record is an incident and that denial access is recorded, but it does not require a durable incident recorder, define combined audit-and-incident failure, or make denial transaction ownership explicit. The asynchronous handoff boundary is described generically, and orchestration now owns the durable Outbox/Inbox mechanism.

This change strengthens those durability semantics and makes the orchestration ownership of asynchronous handoff explicit on the audit side. It does not modify the archived change.

## Goals / Non-Goals

**Goals:**

- Require a durable, explicit incident recorder for required audit-write failures.
- Define combined audit and incident failure behavior.
- Make denial-record transaction ownership explicit and consistent with the existing same-transaction rule.
- Make the orchestration-owned asynchronous audit handoff explicit.
- Verify audit idempotency and duplicate handling.

**Non-Goals:**

- Build a general incident-management or alerting subsystem.
- Implement Outbox, Inbox, RabbitMQ, or messaging infrastructure; orchestration owns those.
- Introduce a second transaction manager or a new persistence abstraction.
- Turn audit into event sourcing or a substitute for operational logs.
- Modify the archived `add-audit-trail` change.

## Decisions

### 1. Incident recording is a contract, not a log line

A required audit-write failure is an incident. Production composition must supply a durable incident recorder; a no-op recorder is a composition error. The incident is operational evidence and never substitutes for the missing audit record.

### 2. Both-failure behavior fails closed and stays observable

If the audit write and the incident recorder both fail, the operation is not reported successful and the failure is surfaced as an operational error. The platform must not fabricate a success record or silently swallow the failure.

### 3. The application service owns the denial transaction

Denial and accountability records are written within the application service's transaction. The service commits or rolls back the audit record with the business effect. It does not depend on an undocumented caller commit, and it does not add a second transaction manager. This is the same-transaction rule the archived change already established, now made explicit for denials.

### 4. Orchestration owns durable asynchronous handoff

Where audit crosses a transaction or transport boundary, orchestration owns the durable Outbox/Inbox handoff, at-least-once delivery, recovery, retries, and reconciliation. The audit trail owns the record content and asynchronous phase semantics (acceptance, lifecycle transition, final outcome) and references orchestration for delivery. It does not duplicate Outbox/Inbox implementation tasks. PostgreSQL remains authoritative and RabbitMQ is transport; exactly-once execution is not claimed.

This is a cross-capability contract reference, not a dependency reversal. `audit-trail` continues to depend only on `actor-identity`, while orchestration consumes the audit contract, so the dependency graph stays acyclic.

### 5. Idempotency is verified, not assumed

The operation-key-plus-action uniqueness guards against duplicate audit events. Tests cover duplicate and concurrent duplicate submissions using PostgreSQL where persistence is involved, so retries do not append duplicate records.

## Risks / Trade-offs

- [No-op incident recorder in production] -> Reject such composition and require a durable implementation.
- [Silent combined failure] -> Fail closed and surface an operational error.
- [Caller-controlled commit] -> Make the application service own the transaction boundary.
- [Duplicated async handoff logic] -> Reference orchestration ownership instead of reimplementing Outbox/Inbox.
- [Duplicate audit events] -> Enforce and test operation-key uniqueness.

## Migration Plan

1. Add the incident, combined-failure, incident-versus-audit, denial-transaction, no-second-manager, orchestration-handoff, and idempotency requirements through this change delta.
2. Implement the durable incident-recorder contract and production composition guard.
3. Make the denial-record transaction ownership explicit and test success, rollback, and persistence failure.
4. Reference orchestration for asynchronous handoff and implement only the audit-side phase semantics and idempotency tests.
