# Proposal

## Why

The archived `add-project-registration` change required repository de-association and project removal to revoke credentials and clean temporary data, but its normative specification does not define when those irreversible external effects occur relative to the database commit. Performing cleanup or revocation before the state transition is durable can leave the platform unable to retry or reconcile, and a crash between an irreversible effect and the commit can permanently lose consistency. The specification also does not separate logical de-association from physical cleanup or define idempotent, durable, reconcilable cleanup.

## What Changes

- Require PostgreSQL lifecycle and association state transitions to commit before any irreversible external cleanup or credential revocation is requested.
- Define the post-commit boundary for cleanup and revocation.
- Persist the cleanup obligation as a Transactional Outbox record in the same transaction as the business state change, so it commits atomically and is never written in an independent transaction.
- Require the application service to depend on a persistence port implemented by an infrastructure adapter, without importing RabbitMQ, orchestration, provisioning, or a concrete transport.
- Require durable post-commit publication, at-least-once delivery, recovery, and partial-failure reconciliation where cleanup is asynchronous.
- Require cleanup and revocation to be idempotent and safe to retry.
- Preserve the distinction between logical de-association or removal and physical resource cleanup.
- Keep the project domain free of RabbitMQ, Outbox, and Inbox concepts; reference the orchestration and provisioning capabilities that own publication, delivery, and physical cleanup.
- Add implementation tasks and tests; none are marked complete.

## Capabilities

### Modified Capabilities

- `project-registration`: Defines the post-commit ordering, atomic Transactional Outbox persistence of the cleanup obligation, idempotency, reconciliation, and logical-versus-physical distinction for de-association and removal cleanup.

## Impact

This change only refines the `project-registration` capability owned historically by the archived `add-project-registration` change. It coordinates with the active `add-control-plane-orchestration` change, which owns durable asynchronous handoff and Outbox/Inbox, and with the active `add-restricted-execution-provisioning` change, which owns physical resource cleanup. Coordination happens at the infrastructure boundary; the project domain does not depend on RabbitMQ, Outbox, Inbox, or provisioning, so the dependency direction remains orchestration and provisioning consuming project registration, and the graph stays acyclic. It does not modify the archived change.
