# Design

## Context

See `proposal.md` - Why. The Foundation defines Project, Repository, Execution Request, Execution Session, Workspace, Specification, Git Issue, and Pull Request as distinct concepts (`openspec/changes/establish-specductor-foundation/specs/project-isolation/spec.md`). This change owns the project domain, repository identity, project-repository associations, profile selections, and project lifecycle. It delegates profile definition to `add-configuration-profile-registry`, actor attribution to `add-actor-identity-contract`, audit persistence to `add-audit-trail`, and execution persistence and lifecycle to `add-control-plane-orchestration`.

Implementation follows `docs/adrs/0002-implementation-stack.md`: plain-Python domain, FastAPI/Pydantic at the boundary, SQLAlchemy 2.x synchronous sessions, PostgreSQL via Psycopg 3, Alembic, pytest, uv, Ruff, and mypy.

## Goals / Non-Goals

**Goals:**

- Keep repository identity independent of any project association.
- Model project-repository association with preserved history and explicit lifecycle.
- Define project lifecycle, primary semantics, profile selections, actor attribution, and audit integration.
- Define relationships to execution records using stable identifiers.

**Non-Goals:**

- Persist or manage ExecutionRequest, ExecutionSession, or execution lifecycle.
- Define the Control Plane execution contract, messaging, provisioning, deployment, or GitHub synchronization.
- Implement authentication, authorization policy, or user management.
- Define the physical schema for other capabilities.

## Decisions

### 1. Project is the aggregate root for ownership and governance

A Project is the aggregate root for registration, configuration selections, lifecycle, and governance. Repositories are independent canonical entities; their association to a project is a separate, explicit relationship. Collapsing Project and Repository was rejected because the Foundation requires multiple repositories per project over time.

### 2. Repository identity is independent of project association

A Repository is the canonical identity of a version-controlled source repository and does not depend on the project currently associated with it. It stores its internal identifier, provider, provider-specific external identifier, canonical locator, default branch, and relevant metadata. `(provider, external_id)` is unique across repository identities. A repository can exist with no active project association.

### 3. Project-repository association is an explicit, historical record

`ProjectRepositoryAssociation` binds exactly one project and one repository. It has an identifier, an explicit status (`active` or `closed`), `began_at`, `ended_at`, and the primary flag. Rules:

- A repository has at most one **active** association at a time.
- Closing an association ends its active status and sets `ended_at`; a closed association is never reopened or reused.
- Re-associating a repository creates a **new** association record, even for the same project and repository.
- Historical associations are never reassigned to a different project or repository pair.
- Closing an association does not delete the repository identity or its history.

Uniqueness: `UNIQUE(repository_id) WHERE status = 'active'` and `UNIQUE(project_id) WHERE status = 'active' AND is_primary`. Repository identity has `UNIQUE(provider, external_id)`. These are PostgreSQL constraints, not application-only checks; closed association rows are guarded at the database level against reopening or re-parenting. Application validation may improve error reporting but is never relied on for these invariants.

### 4. Primary repository semantics belong to the active association

The primary designation is a property of the active association, not of the global repository identity.

- A project has at most one primary among its active associations.
- Closing a non-primary association does not affect the primary designation.
- When the primary association closes and another active association exists, the platform promotes deterministically: choose the remaining active association with the earliest `began_at`; break ties by the lexicographically smallest repository canonical identifier (UUIDv7). Promotion is recorded as an audited lifecycle event.
- When no active association remains, the project may have no primary. Operations that require a primary repository (for example, creating a new execution) are rejected until a primary exists.
- Promotion is deterministic, testable, and auditable.

Registration under the initial profile requires at least one active association with a primary. Thereafter the aggregate does not require a repository at all.

### 5. Project identity is mandatory on every project-owned record

Every persisted project-owned record carries exactly one project identity. Queries are project-scoped by default; cross-project reads require an explicit policy-authorized relationship and are audited. Repository identity is the exception that is project-independent by design; its associations carry the project identity.

### 6. Registration validates references, not remote state

Registration validates that required configuration profile selections resolve through the registry and are internally consistent. It does not require a live remote repository; remote reachability is a later integration concern. This keeps registration usable during local-first operation.

### 7. Configuration and policy references are typed, pinned selections

A Project stores `ConfigurationProfileSelection { profile_type, profile_id, version }` from `add-configuration-profile-registry`; it does not inline profile values. The first profile requires four selections, while conditional selections depend on the execution or integration.

| Selection | Scope | First profile | Resolution |
| --- | --- | --- | --- |
| Specification-framework profile | Project | Required | Pinned version; OpenSpec is the initial integration |
| Agent/orchestrator profile | Project | Required | Pinned version; Hermes Agent is the initial integration |
| Execution-environment profile | Project | Required | Pinned version implementing `docs/misc/threat-model.md` |
| Authorization/capability policy | Project | Required | Pinned version; includes approval gates |
| Secret source and credential references | Project | Conditional | Non-secret references resolved through `docs/rfcs/0002-secret-management-integration.md` |
| Audit and retention policy | Project | Optional; deployment default | Default from `docs/misc/data-retention-and-recovery.md` |
| VCS integration profile | Repository | Conditional | Pinned version from `docs/misc/github-integration-permissions.md` |
| CI/CD and registry profile | Project | Deferred | Owned by `add-ci-release-distribution` |
| Tool and LLM provider profile | Project | Deferred; may inherit from the agent profile | Limited to genuine replacement seams |

Registration fails closed when a required selection is missing, unresolvable, or inconsistent. A project stores the pinned version, never a floating `latest`. Profiles are defined by the registry; project registration only validates and stores selections.

### 8. Project lifecycle is explicit and separate from execution lifecycle

A Project has exactly one lifecycle state: `active`, `suspended`, `archived`, or `removed`. These are distinct from execution, specification, Git, and delivery states. Registration enters `active`. Every transition requires an authorized actor context and is recorded in the audit trail.

| State | New executions | Running executions | Allowed transitions | Visibility | Data |
| --- | --- | --- | --- | --- | --- |
| `active` | allowed | allowed | suspend, archive, remove | default lists | complete |
| `suspended` | blocked | finish; authorized cancel or cleanup | reactivate, archive, remove | default lists with flag | complete |
| `archived` | blocked | none (precondition) | unarchive, remove | admin and audit only | complete, read-only |
| `removed` | blocked | none (precondition) | none | audit only | tombstone plus audit; credentials revoked; temporary data cleaned |

| From | To | Trigger | Guard |
| --- | --- | --- | --- |
| (new) | `active` | register | required selections valid; at least one primary association |
| `active` | `suspended` | suspend | authorized actor; reason recorded |
| `suspended` | `active` | reactivate | authorized actor |
| `active`, `suspended` | `archived` | archive | no active executions |
| `archived` | `active` | unarchive | authorized actor |
| `active`, `suspended`, `archived` | `removed` | remove | no active executions; explicit confirmation; authorization |

Visibility and boundary rules:

- Default listings and non-admin queries return `active` and `suspended`; `suspended` may carry a flag.
- `archived` and `removed` are visible only to admin and audit queries.
- Audit and lifecycle transitions remain queryable in every state, including `removed`.
- Associations persist across `suspended` and `archived`; removal closes active associations without deleting repository identities or association history.
- `removed` is terminal; reopening requires a new identity. Direct `active -> removed` is allowed with confirmation, while archive-then-remove is the safer operator path.
- Transitions are idempotent: repeating a completed transition with the same actor and intent does not produce a duplicate effect or audit event.

### 9. Identity is an opaque canonical id plus a mutable human slug

A Project has an immutable opaque canonical identifier (UUIDv7) and a separate mutable slug. A Repository has an immutable canonical identifier and provider/external identity. An Association has its own identifier. Canonical ids are used for foreign keys, events, and audit.

- **Project:** `id` (UUIDv7), `slug` (globally unique, kebab-case, mutable with retained aliases), `display_name` (free text).
- **Repository:** `id` (UUIDv7), `provider`, `external_id`, `locator` (mutable), `default_branch`, metadata.
- **Association:** `id` (UUIDv7), `project_id`, `repository_id`, `status`, `began_at`, `ended_at`, `is_primary`.
- **Rename:** changing a project slug records an alias resolving to the canonical id; a provider rename updates `locator` only.
- **Usage:** APIs, events, and audit use canonical ids; CLI and URLs may use the slug with alias resolution.
- **Removal:** `removed` retires the canonical id and slug permanently by default; the identity is reserved and not reused.
- **Duplicate detection:** a slug collision or a `(provider, external_id)` already known is rejected; an actively associated repository in another project is rejected.

### 10. Removal is a governance tombstone, not a cascade delete

Project removal requires an authorized decision and is rejected while execution records are active. Removal does not hard-delete the project, its repository identities, or its association history. It closes active associations, revokes credentials, cleans temporary data, and leaves a tombstone plus audit evidence. Execution and audit records keep the project identity captured at creation.

### 11. Implementation stack follows ADR-0002

The domain model is plain Python, independent of API schemas and SQLAlchemy. Application services define transaction boundaries; infrastructure maps the domain to PostgreSQL through synchronous SQLAlchemy; schema changes are Alembic migrations. TDD, Ruff, mypy, and PostgreSQL-backed tests are required evidence for each task.

### 12. Execution records are owned by the orchestration change

This capability defines only the relationship from a project and repository association to execution concepts, using stable canonical identifiers. `add-control-plane-orchestration` owns ExecutionRequest and ExecutionSession persistence, execution lifecycle, scheduling, dispatch, recovery, reconciliation, and eligibility enforcement. Project and repository lifecycle state remain owned here; execution lifecycle state remains owned there.

### 13. Canonical identifiers support correlation; broker concepts are external

Project, repository, and association canonical identifiers are stable references available for message correlation. `add-control-plane-orchestration` owns the messaging contract, RabbitMQ, Outbox, Inbox, and related infrastructure. This capability introduces no broker concepts into the project domain model.

## Domain model

- **Project**: aggregate root; canonical `id`, mutable `slug` with aliases, `display_name`, pinned profile selections, lifecycle state.
- **Repository**: canonical identity independent of projects; `id`, `provider`, `external_id`, mutable `locator`, `default_branch`, metadata.
- **ProjectRepositoryAssociation**: `id`, `project_id`, `repository_id`, `status` (`active` or `closed`), `began_at`, `ended_at`, `is_primary`.
- **ConfigurationProfileSelection** (value object): `profile_type`, `profile_id`, `version`, owned by `add-configuration-profile-registry` and referenced here.
- **Execution relations**: project, repository, and association identifiers referenced by execution records owned by `add-control-plane-orchestration`; Workspace, Specification, GitHub Issue, and Pull Request remain external references.

## Data flow and failure behavior

1. An administrator registers a project with pinned selections and an initial repository association; validation fails closed on an unresolvable selection, a duplicate slug, or a repository actively associated elsewhere.
2. Repository association is created explicitly; closing it sets `closed` and `ended_at`; re-association creates a new association row.
3. Closing the primary association triggers deterministic promotion or leaves the project with no primary.
4. Lifecycle transitions require actor context and authorization and are recorded in the audit trail.
5. Queries are filtered by project identity; ambiguous or missing identity returns an error rather than all projects.
6. Removal is a soft tombstone with no cascade deletion of repository identities or association history.

## Risks / Trade-offs

- [Over-modeling before execution exists] -> Limit the model to the named Foundation concepts; execution detail belongs to the orchestration change.
- [Multi-repository complexity arrives early] -> Support one primary association initially but preserve the association model.
- [Cascade-delete temptation] -> Require governance removal and retention instead of implicit deletion.
- [Association history growth] -> Preserve closed associations deliberately; they are the audit trail of ownership.

## Migration Plan

The initial migration `0001_project_registration.py` is currently staged and uncommitted, and has not been applied in any persistent or shared environment. It will be corrected during implementation before the initial commit; this refinement does not create or execute migrations.

Target schema for that initial migration:

1. `projects` with canonical id, display name, lifecycle state.
2. `project_slugs` for current slugs and retained aliases.
3. `repositories` as canonical identity with `UNIQUE(provider, external_id)` and no required `project_id`.
4. `project_repository_associations` with `UNIQUE(repository_id) WHERE status = 'active'` and `UNIQUE(project_id) WHERE status = 'active' AND is_primary`, plus `began_at`/`ended_at`.
5. No execution tables; execution persistence is migrated by `add-control-plane-orchestration`.

If `0001` is ever discovered to be applied in a persistent environment before correction, it must not be rewritten; a forward migration must transform the schema while preserving existing ownership data. No such state is present today.

## Open Questions

None. The profile categories, association history, primary promotion, lifecycle, actor attribution, audit ownership, and execution ownership are decided above. Any future profile category is added through the registry change that justifies it.
