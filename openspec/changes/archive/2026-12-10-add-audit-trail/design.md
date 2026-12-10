# Design

## Context

See `proposal.md` - Why. The Foundation requires project-scoped audit records and preservation after removal, and `add-actor-identity-contract` supplies the actor context used for attribution. The retention classes live in `docs/misc/data-retention-and-recovery.md`. This design keeps the audit trail generic to the Control Plane and independent of any single domain capability.

## Goals / Non-Goals

**Goals:**

- One append-only, persistent audit trail owned by the Control Plane.
- Actor-attributed and correlation-aware records.
- Evidence that survives project removal and entity lifecycle changes.

**Non-Goals:**

- Event sourcing or rebuilding domain state from audit events.
- A replacement for application logs, metrics, tracing, or execution logs.
- Authentication, authorization policy evaluation, or identity management.
- Defining the retention periods themselves; those follow the retention policy.

## Decisions

### 1. The audit trail is generic platform state

The trail owns records about audited actions, not domain aggregates. It references entities by type and identifier and does not depend on `add-project-registration` or any domain change. This keeps dependency direction acyclic: `add-audit-trail` depends only on `add-actor-identity-contract`.

### 2. Append-only by construction

Audit records are insert-only. Normal application paths have no update or delete operation for audit records. Corrections are appended as new records that reference the prior event, preserving history rather than rewriting it. Hard deletion is reserved for an explicit retention disposition, never for ordinary operations.

### 3. The record is a small, fixed envelope

The minimum record is the event identifier, entity type and identifier, action, actor context, timestamp, outcome, `correlation_id`, and contextual metadata. Contextual metadata is structured and non-secret. Secret values and credentials are never stored in audit records.

### 4. Actor attribution delegates to the actor contract

Audit does not define its own identity model. It consumes the `actor-identity` context and stores the actor fields on each record. This is why the audit change depends on the actor contract and not on a domain capability.

### 5. Correlation and idempotency use an operation key

Each audited action carries the platform `correlation_id` from the originating operation. A uniqueness rule on the operation key plus action prevents a retried operation from appending duplicate audit events. This mirrors the idempotency discipline used by the messaging layer without making audit part of messaging.

### 6. Visibility is policy-driven and survives removal

Audit queries are authorized by policy. Administrative and audit queries can include records for entities that are archived or removed. When a project is removed, its audit records are not cascaded away; the audit record references the entity by type and canonical identifier, not by a foreign key that cascades.

### 7. Failure to audit is an incident, not a silent loss

When a required audit event cannot be persisted, the platform records an incident and does not report the audited operation as silently successful. Audit failure handling is explicit and observable.

### 8. Audit is not event sourcing

The trail records what happened for accountability; it is not the authoritative source used to rebuild aggregates. Domain state remains owned by its aggregates.

### 9. Audit commits with the business transaction when they share a boundary

When a business state change and its required audit record are written within the same PostgreSQL transaction, they commit or roll back together. An operation is reported successful only after its required audit record is durably committed, and a persisted successful audit record never describes a business change that was rolled back. The exact transaction plumbing is an implementation detail of this change, provided the guarantee holds.

### 10. Asynchronous operations separate acceptance, transitions, and outcome

For asynchronous operations, an acceptance record is durably committed before processing continues, lifecycle transitions are recorded as they occur, and the final outcome is recorded separately, correlated by the platform `correlation_id`. Where the operation crosses a transaction or transport boundary, a durable handoff and recoverable processing ensure required audit records are not lost. This uses the existing PostgreSQL and RabbitMQ architecture: PostgreSQL remains authoritative and RabbitMQ remains transport. It does not introduce event sourcing.

## Risks / Trade-offs

- [Audit becomes a second source of truth] -> Keep it append-only evidence and never rebuild domain state from it.
- [Unbounded growth] -> Apply the retention policy and archive/rollup dispositions; keep default retention per the retention doc.
- [Audit write couples to business transactions] -> For same-transaction operations, commit business state and the required audit record together, and never report success before durable audit; the mechanism is chosen by this change.
- [Sensitive metadata leaks] -> Persist only non-secret references and redact values.
