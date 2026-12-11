# Proposal

## Why

The foundation requires a governed execution contract and keeps the Control Plane authoritative over persistent state, but it does not define the lifecycle states, authorization, timeout, cancellation, status, evidence, approval, session recovery, or integration semantics that an execution must follow. Without this change, orchestration integrations such as Hermes Agent could become de facto owners of execution state, authorization, or delivery decisions.

## What Changes

- Introduce the `execution-lifecycle` capability.
- Introduce the `messaging-infrastructure` capability as a core part of the Control Plane.
- Adopt a dedicated asynchronous message broker, with RabbitMQ as the initial implementation, as platform infrastructure in the initial MVP.
- Own the persistence of Execution Request and Execution Session records and the execution lifecycle, so no other change duplicates them.
- Enforce project eligibility before accepting or dispatching an execution, including `suspended`, `archived`, `removed`, and no-primary-repository conditions.
- Define the versioned Control Plane–orchestration integration contract, its dispatch envelope, and its event model.
- Define lifecycle states and transitions that remain distinct from specification, Git, and delivery states.
- Propagate the shared actor context through asynchronous execution work and record execution lifecycle and governance events through the audit trail.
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

This change adds capability specifications, design, and implementation tasks for Control Plane lifecycle coordination, execution persistence, orchestration integration, and the platform messaging infrastructure. It depends on `add-project-registration` for project, repository, and association references; on `add-configuration-profile-registry` to resolve pinned execution profiles; on `add-actor-identity-contract` to attribute and propagate actors; and on `add-audit-trail` to record lifecycle and governance events. It is the sole owner of Execution Request and Execution Session persistence and lifecycle, and it precedes `add-restricted-execution-provisioning`, which enforces the execution contract. It is the primary owner of both the Control Plane–orchestration contract and the platform messaging contract referenced by the provisioning, deployment, GitHub, and specification changes. RabbitMQ is an initial implementation of the broker, not a domain dependency, and PostgreSQL remains the authoritative state store. See `openspec/changes/establish-specductor-foundation/design.md` Decision 2 and `docs/adrs/0001-control-plane-execution-plane.md`.

## Architectural Review Reconciliation

The 2026-12-11 Final Architectural Review returned a **BLOCK** verdict. This change remains open and must not be archived until the blocking and high findings are implemented and reviewed. The review findings are rehomed into focused follow-up changes rather than hidden behind completed task checkboxes:

- `enforce-trusted-execution-authorization` (BLOCK-01, HIGH-02)
- `enforce-concurrency-safe-execution-state` (BLOCK-02, HIGH-05, MEDIUM-06)
- `enforce-fail-closed-runtime-dispatch` (BLOCK-03)
- `complete-messaging-backed-orchestration` (HIGH-01, MEDIUM-03, MEDIUM-07, LOW-04)
- `add-local-rabbitmq-messaging-infrastructure` (MEDIUM-07 transport evidence)
- `enforce-execution-evidence-and-approval-governance` (HIGH-03, HIGH-04, MEDIUM-01, LOW-02, LOW-05)
- `enforce-runtime-cancellation-and-reconciliation` (HIGH-06, MEDIUM-02)
- `enforce-messaging-data-safety-and-inbox-retention` (MEDIUM-04, MEDIUM-05, LOW-06)
- `add-hermes-runtime-homologation-environment` (follow-up runtime evidence; not required for archive while unverified capabilities remain disabled)
- `add-control-plane-observability` (LOW-01 follow-up)

The baseline implementation remains useful, but the affected tasks are no longer claimed as complete until the focused changes land.

## Residual Baseline Scope

This change retains only baseline responsibilities that are implemented and verified by the current code and tests:

- Execution contract and dispatch envelope records.
- Explicit lifecycle state machine and invalid-transition rejection.
- Three-layer event classification and stable platform event mapping.
- Interruption and recovery decision states.
- Baseline execution/session persistence and canonical references.
- Project eligibility enforcement.
- Actor-context propagation and baseline execution audit records.
- Messaging abstraction, envelope contract, ActorContext composition, and durable handoff primitives.

It does not claim complete authorization, concurrency safety, messaging reliability, approval governance, cancellation/timeout enforcement, reconciliation completeness, Hermes homologation, or cross-cutting test coverage. Those responsibilities are owned by the focused changes listed above.
