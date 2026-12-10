# Design

## Context

See `proposal.md` - Why. `add-project-registration` Decision 6 requires projects to pin typed profile versions, but the profile definitions have no owner. The Foundation already treats specification frameworks, orchestrators, execution environments, and authorization policy as replaceable seams with project- or deployment-scoped configuration. This design gives those seams a single registry without coupling to any provider.

## Goals / Non-Goals

**Goals:**

- One shared, authoritative registry of typed, immutable, versioned profiles.
- A pinned selection reference that projects store.
- Fail-closed validation and resolution.
- Deprecation that preserves history and never silently upgrades.

**Non-Goals:**

- Storing secret values; selections reference external secret sources instead.
- Becoming a general runtime configuration store.
- Coupling to Hermes, OpenCode, OpenSpec, DeepSeek, or any specific provider.
- Implementing authentication or authorization decisions.

## Decisions

### 1. The registry is a shared Control Plane capability

Profiles are shared definitions, not project rows. Projects store only selections. The registry is independent of `add-project-registration`, so profile definitions survive project removal and multiple projects resolve against the same authority.

### 2. A profile is typed, identified, and versioned

A profile is `(profile_type, profile_id, version)` plus a schema-validated definition, declared compatibility, and availability status. The type comes from a closed, justified category set. The initial categories are:

| Category | Purpose |
| --- | --- |
| Specification framework | Resolves the SDD framework integration |
| Agent/orchestrator runtime | Resolves the orchestration runtime integration |
| Execution environment | Resolves image, mounts, egress, and limits policy |
| Authorization policy | Resolves approval gates and capability policy |

New categories require a stated Foundation or implementation justification.

### 3. Definitions are immutable; change means a new version

Published definitions cannot be edited. A change publishes a new version. This makes a pinned reference stable and auditable, and prevents an edit from silently changing an existing project's meaning.

### 4. Selections are pinned references, never floating

The selection value object is `ConfigurationProfileSelection { profile_type, profile_id, version }`. A floating `latest` reference is rejected. `add-project-registration` stores these selections; `add-control-plane-orchestration` resolves them when authorizing and dispatching an execution. The value object is owned by this capability so both consumers share one definition.

### 5. Resolution fails closed

Resolution succeeds only for a known, valid, published version whose declared compatibility is satisfied. Missing, unknown, invalid, or incompatible references fail rather than falling back to a default. Registration validates that each required selection resolves; execution authorization re-resolves to confirm the selected version is still valid.

### 6. Deprecation preserves history and blocks only new selections

A deprecated version remains resolvable for existing pinned selections and historical executions. It is flagged as deprecated and may be blocked for new selections, but it is never silently replaced or auto-upgraded. Retiring a version entirely is an explicit, later disposition that still must not rewrite historical records.

### 7. Validation boundary is split by concern

The registry validates a definition against its category schema. `add-project-registration` validates that a project's required selections exist and resolve. `add-control-plane-orchestration` resolves selections during authorization. No layer re-implements another's validation.

### 8. Provider-neutral and secret-free

Definitions describe integration identity and policy, not provider protocol. Secret values are never profile content; a profile may hold a non-secret reference resolved through the secret-management integration.

### 9. Bootstrap

The registry ships published initial versions for the four required categories so the first project can register. Seeding is an implementation/deployment concern; the contract requires that the seeded versions are published, versioned, and resolvable like any other.

## Risks / Trade-offs

- [Registry becomes a general config store] -> Restrict to typed, schema-validated profiles and reject untyped configuration.
- [Version sprawl] -> Require deprecation metadata and compatibility declarations; no auto-upgrade.
- [Consumer re-implements validation] -> Fix the validation boundary in Decision 7 and reference it from both consumers.
- [Bootstrap ambiguity] -> Ship initial published versions for the required categories before registration is enabled.
