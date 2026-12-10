# Proposal

## Why

The foundation requires a governed execution contract and keeps the Control Plane authoritative over persistent state, but it does not define the lifecycle states, authorization, timeout, cancellation, status, evidence, or recovery semantics that an execution must follow. Without this change, orchestration integrations such as Hermes Agent could become de facto owners of execution state.

## What Changes

- Introduce the `execution-lifecycle` capability.
- Define the governed execution contract: identity, project and repository binding, authorized capabilities, input/output references, timeout, cancellation, status, evidence, and recovery.
- Define lifecycle states and transitions that remain distinct from specification, Git, and delivery states.
- Make the orchestrator an integration that reports to the Control Plane rather than an authority.

## Capabilities

### New Capabilities

- `execution-lifecycle`: Defines the governed execution contract, lifecycle states, authorization, cancellation, evidence, and recovery semantics owned by the Control Plane.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for Control Plane lifecycle coordination. It depends on `add-project-registration` for execution records and precedes `add-restricted-execution-provisioning`, which enforces the contract. See `openspec/changes/establish-specductor-foundation/design.md` Decision 2.
