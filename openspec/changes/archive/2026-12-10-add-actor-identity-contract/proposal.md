# Proposal

## Why

Lifecycle, registration, approval, and audit requirements repeatedly depend on an "authorized administrator" or "authorized actor", but the platform never defines how the initiator of an operation is identified, propagated, and recorded. Without a minimum actor contract, those requirements cannot be implemented or audited consistently, and system-generated operations would have no accountable origin.

## What Changes

- Introduce the `actor-identity` capability: a minimum actor contract that identifies who initiated a Control Plane operation.
- Define the actor fields `actor_id`, `actor_type` (`human`, `system`, `service`), `actor_source`, and `authorization_context`.
- State explicitly that actor identification is **not** authorization; the Control Plane remains the sole owner of authorization decisions.
- Require the actor context to be propagated across asynchronous operations and recorded on audited records.
- Require system-generated operations to carry an identifiable system actor rather than an empty or implicit origin.
- Require explicit handling of missing or invalid actor context for operations that need accountability.
- Explicitly exclude authentication providers, password or session management, role management, and user directories from this capability.

## Capabilities

### New Capabilities

- `actor-identity`: Defines the minimum actor context used to identify and attribute the initiator of a Control Plane operation, without implementing authentication, authorization policy, or user management.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for the shared actor contract. It is a dependency of `add-audit-trail`, and is referenced by `add-project-registration` and `add-control-plane-orchestration` wherever an operation needs accountable attribution. It refines, without replacing, the authorization and auditability principles in `establish-specductor-foundation` (`platform-security-governance`). It introduces no executable authentication or user-management behavior.
