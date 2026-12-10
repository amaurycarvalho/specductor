# Design

## Context

The archived `add-project-registration` change stated that de-association closes the association, revokes credentials, and cleans temporary data, and that removal closes active associations and revokes credentials. See `openspec/changes/archive/2026-12-10-add-project-registration/design.md` Decisions 3, 10, and the de-association guards requirement. The ordering between the database commit and those irreversible external effects was not specified, and cleanup durability, idempotency, reconciliation, and the logical-versus-physical distinction were left implicit.

The active `add-control-plane-orchestration` change owns the Transactional Outbox and Inbox and the publisher that delivers committed records. The active `add-restricted-execution-provisioning` change owns physical resource cleanup and idempotent cleanup execution. This change defines the project-registration side of the contract: the business obligation and its atomic persistence, without taking ownership of publication or physical cleanup.

## Goals / Non-Goals

**Goals:**

- Commit lifecycle and association state transitions before irreversible external effects.
- Persist the cleanup obligation as a Transactional Outbox record in the same transaction as the business change.
- Define durable, recoverable post-commit publication and at-least-once delivery.
- Make cleanup and revocation idempotent and retry-safe.
- Define partial-failure reconciliation.
- Separate logical de-association or removal from physical cleanup.
- Keep the domain transport-neutral and the capability boundaries acyclic.

**Non-Goals:**

- Implement the Outbox table, publisher, Inbox, RabbitMQ, or messaging infrastructure; orchestration and infrastructure own those.
- Implement credential revocation or workspace/resource cleanup; provisioning owns those.
- Import RabbitMQ, orchestration, provisioning, or a concrete transport into project registration.
- Write the Outbox record in an independent transaction or claim exactly-once delivery.
- Modify the archived `add-project-registration` change.

## Decisions

### 1. Commit first, then request external effects

The database is authoritative. The association closure or removal commits first. Only after commit does the platform publish the cleanup obligation. This prevents a crash or rollback from leaving an irreversible external effect that the platform cannot reconcile against committed state.

### 2. The Transactional Outbox guarantees atomic persistence

When a business transition requires subsequent physical cleanup, the owning application service:

1. performs the business-state transition;
2. persists the corresponding durable cleanup obligation as an Outbox record in the same PostgreSQL transaction;
3. commits both atomically;
4. after commit, lets the infrastructure publisher publish the obligation to the configured transport;
5. lets the receiving orchestration or provisioning component process it asynchronously;
6. relies on idempotent processing, retries, and reconciliation.

The Outbox record is written in the owning unit of work; there is no independent transaction for it. This guarantees that a failed business transaction cannot leave a committed obligation and that a committed transition cannot silently lose its obligation.

### 3. Publication and delivery are durable and at-least-once

The Outbox publisher owns publication after commit. Broker unavailability does not invalidate the committed business transition or destroy the pending obligation; publication failures are recoverable. Delivery is at-least-once with idempotent consumers, and correlation and causation identifiers are preserved. Exactly-once delivery is not claimed.

### 4. Cleanup is idempotent and retry-safe

Delivery may be duplicated, so revocation and cleanup must be idempotent. Repeating an obligation converges to the same outcome.

### 5. Partial failures are reconciled, not hidden

A partially completed revocation or cleanup is detected and reconciled. It is not reported as complete success and it is not silently dropped. Reconciliation completes or retries the remaining work.

### 6. Logical state and physical state are distinct

The committed logical transition is valid on its own. Physical cleanup may lag, be pending, or fail without reversing the logical de-association or removal. Pending cleanup is represented distinctly so operators can see outstanding work.

### 7. Ownership and dependency boundaries stay acyclic

Project registration owns the business transition and the requirement to persist the cleanup obligation. The application service depends on a persistence port implemented by an infrastructure Outbox adapter that joins the same unit of work and database transaction; the Outbox table and publisher belong to infrastructure and are delivered by orchestration. Provisioning owns physical execution and reconciliation. Project registration does not import RabbitMQ, the orchestration module, the provisioning implementation, or any concrete transport, and exposes the obligation in transport-neutral domain terms. The dependency direction therefore remains orchestration and provisioning consuming project registration, with no reverse dependency cycle.

## Risks / Trade-offs

- [Cleanup before commit] -> Commit first and persist the obligation in the same transaction.
- [Independent Outbox transaction] -> Forbid it; the Outbox write joins the owning unit of work.
- [Lost cleanup after crash] -> Durable Outbox record plus orchestration-owned publication and recovery.
- [Duplicate cleanup] -> Require idempotent, retry-safe operations.
- [Hidden partial failure] -> Detect and reconcile partial results.
- [Logical state coupled to physical cleanup] -> Keep them distinct and represent pending cleanup explicitly.
- [Domain polluted with broker concepts] -> Keep the obligation transport-neutral and the adapter in infrastructure.

## Migration Plan

1. Add the post-commit ordering, atomic Outbox persistence, durable publication, idempotency, reconciliation, logical/physical, and ownership requirements through this change delta.
2. Implement the persistence port and the infrastructure Outbox adapter that joins the owning transaction.
3. Integrate with orchestration-owned publication and provisioning-owned idempotent cleanup at the infrastructure boundary.
4. Implement partial-failure reconciliation and expose pending cleanup.
5. No data migration is required beyond persisting the cleanup obligation state where it does not already exist.
