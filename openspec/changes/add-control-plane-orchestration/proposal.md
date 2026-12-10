# Proposal

## Why

The foundation requires a governed execution contract and keeps the Control Plane authoritative over persistent state, but it does not define the lifecycle states, authorization, timeout, cancellation, status, evidence, approval, session recovery, or integration semantics that an execution must follow. Without this change, orchestration integrations such as Hermes Agent could become de facto owners of execution state, authorization, or delivery decisions.

## What Changes

- Introduce the `execution-lifecycle` capability.
- Introduce the `messaging-infrastructure` capability as a core part of the Control Plane.
- Adopt a dedicated asynchronous message broker, with RabbitMQ as the initial implementation, as platform infrastructure in the initial MVP.
- Define the versioned Control Plane–orchestration integration contract, its dispatch envelope, and its event model.
- Define lifecycle states and transitions that remain distinct from specification, Git, and delivery states.
- Define approval and clarification exchange, session management, idempotency, correlation, and recovery.
- Define a platform-owned, versioned messaging contract for commands, events, and responses, independent of RabbitMQ-specific details.
- Define the message envelope, schema versioning, and compatibility rules for independently deployed components.
- Adopt a Transactional Outbox for reliable publication and a Transactional Inbox with idempotent consumers for reliable consumption.
- Define at-least-once delivery, publisher confirms, consumer acknowledgements, bounded retries, and dead-letter handling.
- Define ordering scope, correlation and causation, execution recovery, and reconciliation against PostgreSQL.
- Define messaging authorization, least-privilege broker credentials, and the broker abstraction boundary.
- Define the dedicated adapter boundary that isolates Hermes-specific protocol details and keeps orchestration runtimes replaceable, with dispatch and event delivery carried through the messaging layer.
- Require homologation of the pinned Hermes version before implementation.
- Make the orchestrator an integration that reports to the Control Plane rather than an authority.

## Capabilities

### New Capabilities

- `execution-lifecycle`: Defines the Control Plane governed execution contract, the versioned orchestration integration contract, lifecycle states, authorization, approvals, cancellation, evidence, session recovery, and adapter boundary owned by the Control Plane.
- `messaging-infrastructure`: Defines the Control Plane-owned asynchronous messaging architecture: the platform messaging contract, message envelope and schema versioning, RabbitMQ as the initial broker, Transactional Outbox and Inbox, at-least-once delivery, retries and dead-letter handling, correlation, reconciliation, security boundaries, and the broker abstraction.

### Modified Capabilities

None.

## Impact

This change adds capability specifications, design, and implementation tasks for Control Plane lifecycle coordination, orchestration integration, and the platform messaging infrastructure. It depends on `add-project-registration` for the execution and project identifiers used for correlation and precedes `add-restricted-execution-provisioning`, which enforces the execution contract. It is the primary owner of both the Control Plane–orchestration contract and the platform messaging contract referenced by the provisioning, deployment, GitHub, and specification changes. RabbitMQ is an initial implementation of the broker, not a domain dependency, and PostgreSQL remains the authoritative state store. See `openspec/changes/establish-specductor-foundation/design.md` Decision 2 and `docs/adrs/0001-control-plane-execution-plane.md`.
