# Spec Delta

## Purpose

Defines when de-association and removal cleanup and credential revocation occur relative to the database commit, formalizes the Transactional Outbox as the durable mechanism for persisting post-commit cleanup obligations, and requires durable, idempotent, reconcilable cleanup without introducing broker concepts into the project domain.

## ADDED Requirements

### Requirement: State transitions commit before external cleanup

The platform SHALL commit the PostgreSQL association and lifecycle state transitions for de-association or removal before requesting any irreversible external cleanup or credential revocation, and SHALL NOT perform an irreversible external effect before the corresponding state transition is durably committed.

#### Scenario: Committing before cleanup

- **WHEN** an authorized de-association or removal succeeds at the database boundary
- **THEN** the platform requests credential revocation and physical cleanup only after the state transition commits

#### Scenario: Failure before commit

- **WHEN** the state transition fails or rolls back before commit
- **THEN** the platform does not request cleanup or credential revocation

### Requirement: Cleanup obligation persists atomically with the business transition

The owning application service SHALL persist the post-commit cleanup obligation as a Transactional Outbox record within the same PostgreSQL transaction as the business state transition, so the business change and the obligation commit atomically, and SHALL NOT write the obligation in an independent transaction.

#### Scenario: Atomic business change and obligation

- **WHEN** a de-association or removal transition is persisted
- **THEN** the business state change and the corresponding Outbox cleanup obligation are written in one transaction and commit together

#### Scenario: Failed business transaction

- **WHEN** the business transaction fails or rolls back
- **THEN** no committed cleanup obligation remains

#### Scenario: Committed transition is not lost

- **WHEN** the business transition commits
- **THEN** the cleanup obligation is durably persisted with it and cannot be silently lost

### Requirement: Post-commit publication and delivery are durable and at-least-once

An infrastructure publisher SHALL publish the committed Outbox obligation to the configured messaging transport after commit, and the platform SHALL recover publication failures, process delivery at-least-once with idempotent consumers, preserve correlation and causation identifiers, and reconcile uncertain external outcomes; exactly-once delivery SHALL NOT be claimed.

#### Scenario: Broker unavailable

- **WHEN** the messaging transport is unavailable when the obligation is committed
- **THEN** the committed business transition stays valid and the pending obligation remains durable until it is published

#### Scenario: Publication failure is recoverable

- **WHEN** publication of the Outbox obligation fails
- **THEN** the platform recovers and retries publication without losing the obligation

#### Scenario: Duplicate delivery

- **WHEN** the obligation is delivered more than once
- **THEN** idempotent processing converges to the same outcome without a harmful repeated effect

### Requirement: Cleanup and revocation are idempotent and retry-safe

Credential revocation and physical cleanup SHALL be idempotent and safe to retry, so that duplicate or repeated delivery does not produce harmful repeated effects.

#### Scenario: Retrying cleanup

- **WHEN** a cleanup or revocation obligation is processed more than once
- **THEN** the platform converges to the same outcome without a harmful duplicate effect

### Requirement: Partial cleanup failures are reconciled

The platform SHALL detect and reconcile partial cleanup or revocation failures rather than treating them as complete success or silently dropping them.

#### Scenario: Partial revocation failure

- **WHEN** one credential is revoked but another revocation or cleanup step fails
- **THEN** the platform records the partial failure and reconciles the remaining work

#### Scenario: Reconciliation resolves pending work

- **WHEN** reconciliation runs for an association whose cleanup is pending or partially failed
- **THEN** it completes or retries the remaining cleanup and records the result

### Requirement: Logical de-association is distinct from physical cleanup

The platform SHALL represent logical de-association or removal as a committed state independent of the completion of physical resource cleanup, and SHALL represent pending or failed physical cleanup distinctly rather than delaying or reversing the logical state transition.

#### Scenario: Logical state after successful commit

- **WHEN** the association closure or removal commits but physical cleanup is still pending
- **THEN** the platform reports the repository as logically de-associated or the project as removed while representing cleanup as pending

#### Scenario: Physical cleanup failure after logical success

- **WHEN** physical cleanup later fails after the logical transition committed
- **THEN** the logical transition remains valid and the cleanup failure is tracked for reconciliation

### Requirement: Ownership and transport-neutral boundary

The project-registration application service SHALL persist the cleanup obligation through a persistence port implemented by an infrastructure Outbox adapter that participates in the owning unit of work and database transaction, and project registration SHALL NOT import RabbitMQ, the orchestration module, the provisioning implementation, or any concrete messaging transport. The domain SHALL express the obligation in transport-neutral terms.

#### Scenario: Domain model review

- **WHEN** the project domain model is inspected
- **THEN** it expresses the cleanup obligation in transport-neutral terms and references no RabbitMQ, exchange, queue, routing-key, Outbox, or Inbox concept

#### Scenario: Application service uses a persistence port

- **WHEN** the application service records the cleanup obligation
- **THEN** it depends on a persistence port implemented by an infrastructure adapter in the same unit of work, not on a broker or another capability's module

#### Scenario: Responsibility split

- **WHEN** durable cleanup is implemented
- **THEN** Outbox persistence and publication are owned by the infrastructure and orchestration boundaries and asynchronous cleanup execution and reconciliation are owned by the provisioning boundary
