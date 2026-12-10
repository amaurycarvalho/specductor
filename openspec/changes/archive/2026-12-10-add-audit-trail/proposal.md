# Proposal

## Why

The Foundation requires authorization decisions, lifecycle transitions, approval outcomes, and execution identity to be recorded in project-scoped audit records, and project removal must preserve audit evidence. No capability currently owns a persistent, append-only audit trail, so those requirements have no implementable home and risk being satisfied by ad hoc application logs.

## What Changes

- Introduce the `audit-trail` capability as a shared Control Plane capability.
- Define append-only audit semantics and persistent storage ownership.
- Define a minimum audit record: event identifier, entity type and identifier, action, actor context, timestamp, outcome, correlation identifier, and contextual metadata.
- Attribute every audit event to an actor through the shared `actor-identity` contract.
- Define correlation with the originating operation and its idempotency.
- Define access and visibility rules, and retention and preservation behavior.
- Keep audit evidence available after a project is removed.
- Record the outcome of failed audited operations rather than dropping them.
- Keep audit records distinct from application logs and execution logs, and avoid an event-sourcing architecture.

## Capabilities

### New Capabilities

- `audit-trail`: Defines a persistent, append-only Control Plane audit trail with actor attribution, correlation, visibility, retention, and preservation across project removal.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for the shared audit trail. It depends on `add-actor-identity-contract` for actor attribution and on the retention guidance in `docs/misc/data-retention-and-recovery.md`. `add-project-registration` and `add-control-plane-orchestration` depend on it to record lifecycle transitions, authorizations, approvals, and execution identity. It does not depend on any single domain capability, so the audit trail remains generic to the Control Plane.
