# Design

## Context

The archived `add-project-registration` change established four lifecycle states (`active`, `suspended`, `archived`, `removed`) and default visibility for listings. See `openspec/changes/archive/2026-12-10-add-project-registration/design.md` Decision 8. Its normative specification already requires default listings to exclude `archived` and `removed`, but it does not make archived projects explicitly read-only for application mutations, does not separate ordinary lookup by identifier or slug from privileged administrative and audit lookup, and does not state whether `suspended` shares `archived` semantics.

This change closes those gaps without reopening the archived change and without introducing authentication, authorization policy evaluation, or IAM, which remain Control Plane responsibilities.

## Goals / Non-Goals

**Goals:**

- Make `archived` projects explicitly read-only for identity, configuration, and association mutations.
- Preserve the lifecycle transitions already allowed from `archived`.
- Distinguish `suspended` from `archived`.
- Enforce lifecycle immutability at the application and domain boundary.
- Separate ordinary lookup from privileged administrative and audit lookup.
- Enforce a trusted Control Plane authorization decision before privileged access.

**Non-Goals:**

- Implement authentication, authorization policy evaluation, roles, or IAM.
- Assume that receiving an `ActorContext` proves authorization.
- Redefine the lifecycle state set or the allowed transition table.
- Add execution, messaging, or persistence concepts.
- Change the archived `add-project-registration` change.

## Decisions

### 1. Read-only means no content, configuration, or association mutations

An `archived` project is complete and retained for history, but it is not a working boundary. Rename, profile selection changes, new repository associations, and standalone repository de-associations are rejected. Lifecycle transitions allowed from `archived` remain possible because they are governance actions over the project, not content mutations.

### 2. Removal may close associations without contradicting read-only

Removal is an allowed transition from `archived`. It closes active associations as part of the governance decision, not as a standalone de-association. The read-only rule prohibits standalone association mutation but does not block the guarded removal transition.

### 3. Suspended is operational, archived is historical

`suspended` blocks new executions and permits running executions to finish or be cancelled, but the project remains a live boundary. Non-lifecycle mutations remain possible subject to authorization and the normal guards. `archived` is historical and read-only except for its allowed lifecycle transitions.

### 4. Immutability is enforced at the domain boundary

The rule is enforced in the application and domain layers, not only in a transport handler, so an alternative entry point cannot bypass it. This mirrors the archived change's principle that invariants are enforced by the owning layer rather than by a single caller.

### 5. Ordinary and privileged lookup are distinct operations

Ordinary lookup (including lookup by canonical identifier or slug) excludes `archived` and `removed`. Privileged administrative and audit lookup is a separate, explicitly distinguishable application operation that returns historical records. It is not ordinary lookup with an added flag, parameter, or scope string.

### 6. Privileged lookup consumes a trusted authorization decision

The Control Plane authentication and authorization boundary, owned by `platform-security-governance`, produces a trusted authorization decision for privileged lookup. The decision identifies the authenticated actor and the privileged scope and operation, and originates from a trusted mechanism. The project-registration application layer validates that the decision covers the requested privileged operation and enforces it before invoking any privileged repository operation; it does not authenticate the actor or evaluate policy itself. A structurally valid `ActorContext`, an arbitrary flag, a scope string, or a fabricated context grants nothing. Authorized access and denials are recorded through the `audit-trail` contract, which owns record fields and durability. The dependency is project-registration toward the security-governance authorization contract only; it does not point at orchestration or provisioning.

### 7. Required authorization contract

The concrete authorization interface is not yet defined by an active change. This change documents the contract that `platform-security-governance` must own: a privileged lookup request supplies the target operation and the caller's trusted actor context, and the boundary returns or rejects an explicit authorization decision describing the privileged scope. Project registration depends only on this contract. Until the interface is defined, no implementation is implied and no assumption is made that a propagated actor context is authenticated or authorized.

## Risks / Trade-offs

- [Over-blocking archived projects] -> Keep governance transitions (`unarchive`, `remove`) available as explicit exceptions.
- [Confusing suspended with archived] -> State the distinction in the normative requirement and test both.
- [Lookup leaks by identifier] -> Require ordinary lookup by identifier and slug to apply the same exclusion as listings.
- [Ad hoc access scopes] -> Reject caller-supplied privilege flags and require a trusted Control Plane authorization decision.
- [Actor context mistaken for authorization] -> Treat `ActorContext` as attribution only and require a separate authorization decision.
- [Scope creep into IAM] -> Keep authentication and authorization policy with `platform-security-governance`.

## Migration Plan

1. Add the read-only, suspended, lookup, and boundary requirements to the `project-registration` capability through this change delta.
2. Add the trusted privileged-lookup authorization contract to the `platform-security-governance` delta.
3. Implement archived read-only enforcement at the application and domain boundary with tests.
4. Implement the distinct privileged lookup path that enforces the authorization decision, with tests.
5. No data migration is required; the change only constrains mutation, lookup, and authorization behavior.
