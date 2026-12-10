# Proposal

## Why

The foundation establishes that a Project is the durable ownership and governance boundary and may own multiple repositories, but it does not define how projects register, how repository identity relates to a project association, how project lifecycle is governed, or how project-owned records relate to execution. Without this change, implementation could conflate repository identity with project association, require a project to always own a repository, or duplicate execution persistence owned by the orchestration change.

## What Changes

- Introduce the `project-registration` capability and its domain model.
- Separate canonical **Repository identity** from **ProjectRepositoryAssociation**, so a repository can exist independently of any project.
- Define explicit association lifecycle: an active association may be closed and a re-association creates a new association record rather than reopening history.
- Define primary-repository semantics on the active association, including deterministic, auditable promotion when the primary association closes.
- Define independent project registration with typed, pinned configuration and policy profile references resolved through `add-configuration-profile-registry`.
- Define the complete project lifecycle (`active`, `suspended`, `archived`, `removed`), its guarded transitions, visibility, idempotency, and audit requirements.
- Define the relationship between projects, repositories, and execution concepts through stable identifiers, without owning execution persistence or lifecycle.
- Attribute lifecycle transitions to the shared `add-actor-identity-contract` and record them through `add-audit-trail`.
- Preserve a multi-repository model and enforce project isolation across all project-owned records.

## Capabilities

### New Capabilities

- `project-registration`: Registers independent projects, separates repository identity from project associations, pins configuration profile references, governs project lifecycle, and defines relationships to execution records.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for the project domain and persistence. It owns project identity, repository identity, associations, profile selections, and project lifecycle only. It does **not** persist or manage execution requests, execution sessions, or execution lifecycle; those belong to `add-control-plane-orchestration`. It depends on `add-configuration-profile-registry`, `add-actor-identity-contract`, and `add-audit-trail`. It preserves the Foundation decisions in `establish-specductor-foundation` and `docs/adrs/0001-control-plane-execution-plane.md`.
