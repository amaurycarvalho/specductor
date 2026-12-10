# Proposal

## Why

The archived `add-audit-trail` change required audit-write failures to be treated as incidents and denial records to be written, but its normative specification does not require a durable incident recorder, does not define what happens when both the audit write and incident recording fail, and does not make the transaction and commit responsibility for denial records explicit. A production composition could therefore install a silent no-op incident recorder, or report a denial as recorded before its persistence boundary commits. The asynchronous handoff boundary between audit and orchestration is also only implicit.

## What Changes

- Require a reliable incident-recording contract for failures involving required audit writes.
- Remove silent no-op incident recording from production composition.
- Require an explicit, durable incident recorder when the audit trail is integrated into production paths.
- Define behavior when both the audit write and incident recording fail.
- Preserve the distinction between audit records and operational logs.
- Make the application service's transaction ownership for denial and accountability records explicit.
- Require denial records to commit or roll back with the same PostgreSQL transaction rule as other required audit records.
- Make explicit that durable asynchronous audit handoff is owned by Control Plane orchestration through its Outbox/Inbox mechanism, and reference that ownership from the audit contract without duplicating the implementation.
- Require tests proving that missing or failing incident recording cannot silently satisfy durability, and covering audit idempotency and duplicate-record handling.
- Add implementation tasks and tests; none are marked complete.

## Capabilities

### Modified Capabilities

- `audit-trail`: Adds durable incident-recording requirements, explicit denial-record transaction semantics, and the cross-capability ownership reference for asynchronous handoff.

## Impact

This change refines the `audit-trail` capability owned historically by the archived `add-audit-trail` change. It records that `add-control-plane-orchestration` owns the durable asynchronous handoff, but this is a cross-capability contract reference rather than a new dependency: `audit-trail` continues to depend only on `actor-identity`, and `add-control-plane-orchestration` consumes the audit contract. It does not duplicate Outbox/Inbox implementation tasks, modify the archived change, introduce an incident-management subsystem, or add a second transaction manager.
