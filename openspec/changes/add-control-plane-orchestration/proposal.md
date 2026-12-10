# Proposal

## Why

The foundation requires a governed execution contract and keeps the Control Plane authoritative over persistent state, but it does not define the lifecycle states, authorization, timeout, cancellation, status, evidence, approval, session recovery, or integration semantics that an execution must follow. Without this change, orchestration integrations such as Hermes Agent could become de facto owners of execution state, authorization, or delivery decisions.

## What Changes

- Introduce the `execution-lifecycle` capability.
- Define the versioned Control Plane–orchestration integration contract, its dispatch envelope, and its event model.
- Define lifecycle states and transitions that remain distinct from specification, Git, and delivery states.
- Define approval and clarification exchange, session management, idempotency, correlation, and recovery.
- Define the dedicated adapter boundary that isolates Hermes-specific protocol details and keeps orchestration runtimes replaceable.
- Require homologation of the pinned Hermes version before implementation.
- Make the orchestrator an integration that reports to the Control Plane rather than an authority.

## Capabilities

### New Capabilities

- `execution-lifecycle`: Defines the Control Plane governed execution contract, the versioned orchestration integration contract, lifecycle states, authorization, approvals, cancellation, evidence, session recovery, and adapter boundary owned by the Control Plane.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for Control Plane lifecycle coordination and orchestration integration. It depends on `add-project-registration` for execution records and precedes `add-restricted-execution-provisioning`, which enforces the execution contract. It is the primary owner of the Control Plane–orchestration contract referenced by the deployment, GitHub, and specification changes. See `openspec/changes/establish-specductor-foundation/design.md` Decision 2 and `docs/adrs/0001-control-plane-execution-plane.md`.
