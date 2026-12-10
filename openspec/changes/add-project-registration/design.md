# Design

## Context

The foundation defines Project, Repository, Execution Request, Execution Session, Workspace, Specification, Git Issue, and Pull Request as distinct concepts. This change specifies how registration and the governed execution record domain persist those concepts. It builds on `openspec/changes/establish-specductor-foundation/specs/project-isolation/spec.md` and `docs/adrs/0001-control-plane-execution-plane.md`.

Implementation follows `docs/adrs/0002-implementation-stack.md`: the Control Plane is Python with FastAPI, Pydantic v2, SQLAlchemy 2.x synchronous sessions, PostgreSQL via Psycopg 3, Alembic migrations, pytest, uv, Ruff, and mypy. The domain model is plain Python and does not depend on API schemas or SQLAlchemy.

## Goals / Non-Goals

**Goals:**

- Define the Project aggregate and its repository association.
- Define project-scoped execution request and session records with explicit references.
- Preserve a multi-repository model while supporting one primary repository initially.
- Keep Git references external to platform records.

**Non-Goals:**

- Define the Control Plane execution contract, provisioning, or orchestration transport.
- Implement a user interface, deployment assets, or GitHub synchronization.
- Prescribe a physical database schema beyond ownership and relationships.

## Decisions

### 1. Project is the aggregate root

A Project is the aggregate root for registration and governance. A Repository is an entity associated with exactly one Project. Removing or transferring a repository is a project-scoped operation. Collapsing Project and Repository was rejected because the foundation requires the project to own multiple repositories over time.

### 2. Execution records are separate from Git references

An Execution Request expresses authorized intent; an Execution Session records a bounded run. Both carry project and repository references plus workspace and specification references. Git Issue and Pull Request references are external attributes, never substitutes for an execution record. This keeps specification and platform lifecycle authoritative over collaboration state.

### 3. Project identity is mandatory on every record

Every persisted aggregate, entity, and execution record carries a project identity. Queries are project-scoped by default. Cross-project reads require an explicit policy-authorized relationship and are audited.

### 4. Registration validates references, not remote state

Registration validates that referenced configuration and policy records exist and are internally consistent. It does not require a live remote repository; remote reachability is a later integration concern. This keeps registration usable during local-first operation.

### 5. Removal is blocked by active work

A project removal requires an authorized decision and is rejected while execution records are active. Removal is a governance action, not a cascade delete. Audit records remain available per `docs/misc/data-retention-and-recovery.md`.

### 6. Configuration and policy references are typed and pinned

A Project references configuration and policy by typed, versioned profile rather than inline values. The first registration profile requires four explicit references and derives the rest from a deployment default, while secret values always remain external references. Shared profile definitions are immutable and pinned per project so a profile update cannot silently change an existing project's authorization or execution behavior.

| Reference type | Scope | First profile | Resolution |
| --- | --- | --- | --- |
| Specification-framework profile | Project | Required | Pinned profile; OpenSpec is the initial integration |
| Agent/orchestrator profile | Project | Required | Pinned profile; Hermes Agent is the initial integration |
| Execution-environment profile (image, mounts, egress, limits) | Project | Required | Pinned profile implementing `docs/misc/threat-model.md` |
| Authorization/capability policy, including approval gates | Project | Required | Pinned policy profile |
| Secret source and credential references | Project | Conditional; required when an execution needs a credential | Non-secret references resolved through `docs/rfcs/0002-secret-management-integration.md` |
| Audit and retention policy | Project | Optional; deployment default | Default from `docs/misc/data-retention-and-recovery.md` |
| VCS integration profile | Repository | Conditional; required when the GitHub integration is active | Pinned profile from `docs/misc/github-integration-permissions.md` |
| CI/CD and registry profile | Project | Deferred | Owned by `add-ci-release-distribution` |
| Tool and LLM provider profile | Project | Deferred; may inherit from the agent profile | Limited to genuine replacement seams |

Registration fails closed when a required reference is missing or inconsistent. A project stores the pinned version of each selected profile, not a floating "latest".

### 7. Repository transfer is deferred and history is snapshotted

Repository ownership transfer is not implemented in this change. A Repository has a stable identity independent of its owner, and every execution and audit record stores the project identity in effect at creation rather than deriving it from the repository's current owner. This keeps historical records immutable and lets transfer be added later without a destructive migration.

- The manual first-profile path is: remove the repository from project A (allowed only with no active executions, retaining history), then register it under project B.
- A future transfer operation must be authorized, audited, guarded by the no-active-execution rule, and must never re-parent existing execution or audit records.
- Queries must scope by the record's captured project identity, not by the repository's current owner.

### 8. Project lifecycle is explicit and separate from execution lifecycle

A Project has exactly one of four lifecycle states: `active`, `suspended`, `archived`, or `removed`. These states are distinct from execution, specification, Git, and delivery states. Registration enters `active`. Suspension blocks new executions but lets running executions finish; an authorized actor may still cancel or clean them up. Archival is operational retirement and requires no active executions. Removal produces a terminal tombstone and requires no active executions, an explicit confirmation, and authorization; the identity is reserved and never reused. Audit records survive every transition.

| State | New executions | Running executions | Allowed transitions | Visibility | Data |
| --- | --- | --- | --- | --- | --- |
| `active` | allowed | allowed | suspend, archive, remove | default lists | complete |
| `suspended` | blocked | finish; authorized cancel or cleanup | reactivate, archive, remove | default lists with flag | complete |
| `archived` | blocked | none (precondition) | unarchive, remove | admin and audit only | complete, read-only |
| `removed` | blocked | none (precondition) | none | audit only | tombstone plus audit; credentials revoked; temporary data cleaned |

Allowed transitions:

| From | To | Trigger | Guard |
| --- | --- | --- | --- |
| (new) | `active` | register | required references valid |
| `active` | `suspended` | suspend | authorized decision; reason audited |
| `suspended` | `active` | reactivate | authorized decision |
| `active`, `suspended` | `archived` | archive | no active executions |
| `archived` | `active` | unarchive | authorized decision |
| `active`, `suspended`, `archived` | `removed` | remove | no active executions; explicit confirmation; authorization |

Visibility and boundary rules:

- Default listings and non-admin queries return `active` and `suspended`; `suspended` may carry a flag.
- `archived` and `removed` are visible only to admin and audit queries.
- Audit records and lifecycle transitions remain queryable in every state, including `removed`.
- Repository associations persist across `suspended` and `archived`; on `removed` they become tombstones consistent with Decision 7.
- `removed` is terminal; reopening requires a new identity. Direct `active -> removed` is allowed with confirmation, while archive-then-remove is the safer operator path.

### 9. Identity is an opaque canonical id plus a mutable human slug

A Project and a Repository each have an immutable, opaque canonical identifier (UUIDv7) used for foreign keys, events, and audit records. Human ergonomics come from a separate mutable locator, so renaming never changes the canonical id. The canonical id and retired slug of a `removed` project are never reused by default. Duplicate detection uses the human locator and the repository's external identity, not a client-supplied canonical id.

- **Project:** `id` (UUIDv7, canonical), `slug` (globally unique, kebab-case, mutable with retained aliases), `display_name` (free text).
- **Repository:** `id` (UUIDv7, canonical), `provider`, `external_id`, `locator` (mutable), `default_branch`, `primary`.
- **Rename:** changing a project slug records an alias that resolves to the canonical id; a provider rename updates `locator` only.
- **Usage:** APIs, events, and audit records use the canonical id; CLI and URLs may use the slug with alias resolution.
- **Removal:** `removed` retires the canonical id and slug permanently by default, consistent with Decision 8.
- **Duplicate detection:** a slug collision or a `(provider, external_id)` already associated with another project is rejected.

### 10. Repository de-association is distinct from project removal

De-associating (de-registering) a repository is a per-repository soft operation, not a delete and not a project removal. The Repository keeps its canonical `id`, `provider`, `external_id`, and history, and becomes `detached` so it can be re-associated under the manual transfer path of Decision 7. Project removal is project-wide and terminal (Decision 8) and detaches every repository.

| Operation | Scope | Guard | Effect |
| --- | --- | --- | --- |
| detach repository | one repository | no active executions for that repository; the project retains at least one repository while `active` or `suspended` | association closes; status `detached`; credentials revoked; temporary data cleaned; hidden from default lists |
| re-associate repository | one repository | repository is `detached` or new; `(provider, external_id)` is not actively associated elsewhere | association opens, preserving canonical identity and prior history |
| remove project | whole project | no active executions in the project | project becomes `removed`; all repositories detach |

- `(provider, external_id)` is unique only among active associations, so a detached repository can be re-bound without allowing two active owners.
- De-association never deletes the repository; its execution, audit, log, and artifact history stays bound to the project identity captured at creation.
- Re-association preserves the canonical `id`; the previous project keeps its historical records and the new project sees only executions created after re-association.
- Credentials for a detached repository are revoked and its temporary workspaces, worktrees, caches, and non-retained logs are cleaned.

### 11. Implementation stack follows ADR-0002

The domain model is plain Python, independent of both API schemas and SQLAlchemy. Application services define transaction boundaries; infrastructure maps the domain to PostgreSQL through SQLAlchemy 2.x with synchronous sessions; schema changes are Alembic migrations. FastAPI and Pydantic are limited to external interfaces and configuration. TDD, Ruff, mypy, and PostgreSQL-backed tests are required evidence for each task. See `docs/adrs/0002-implementation-stack.md`.

### 12. Execution sessions reference, but do not depend on, an orchestration runtime session

An ExecutionSession is the platform's managed lifecycle record. An orchestration runtime session identity, when present, is a correlated attribute supplied through the Control Plane integration contract owned by `add-control-plane-orchestration`; it is not the platform's source of truth and not the ExecutionSession itself. Replacing the orchestration runtime leaves ExecutionRequest, ExecutionSession, workspace, evidence, and audit records intact. Project and repository lifecycle state remain owned by this capability, while execution lifecycle state remains owned by `add-control-plane-orchestration`.

### 13. Canonical identifiers support message correlation

The canonical UUIDv7 identifiers defined in Decision 9 are the stable references used for asynchronous message correlation owned by `add-control-plane-orchestration`. Project, repository, execution request, and execution session identifiers are available to correlate messages without exposing slugs or mutable locators. Workspace, specification, GitHub issue, and pull request references remain external, correlated through the owning records rather than promoted to platform message identities.

This capability does not introduce RabbitMQ, exchanges, queues, routing keys, Outbox, Inbox, or other broker concepts into the project domain model. Message publication and consumption records belong to the messaging infrastructure owned by `add-control-plane-orchestration`; this change only guarantees that the identifiers and relationships needed for correlation exist and are stable.

## Domain model

The domain model keeps the following concepts distinct and does not conflate them:

- **Project**: a logical software project managed by SpecDuctor and the aggregate root for ownership and governance. It has a canonical `id` (UUIDv7), unique mutable `slug` with retained aliases, `display_name`, pinned configuration and policy profile selections, and lifecycle state (`active`, `suspended`, `archived`, or `removed`).
- **Repository**: a version-controlled source repository associated with a project. It has a canonical `id` (UUIDv7), `provider`, `external_id`, mutable `locator`, default branch, primary flag, and association status (`associated` or `detached`); it has at most one active project association, with ownership transfer deferred. A project may own multiple repositories even when the first profile supports one primary repository.
- **ExecutionRequest** (entity): a request to perform an authorized unit of work; it records the intent, project and repository references, and capability references.
- **ExecutionSession** (entity): a managed execution lifecycle associated with an orchestration runtime; it records a bounded run, status, workspace reference, specification reference, evidence references, and the project identity captured at creation.
- **Workspace**: an isolated working environment associated with an execution; stored as an external identifier resolved by the provisioning capability.
- **Specification**: the technical source of truth defining intended behavior and requirements; stored as an external identifier resolved by the specification-synchronization capability and referenced, not duplicated.
- **GitIssueRef** (value object): a GitHub issue used for governance and tracking; an external collaboration identifier.
- **PullRequestRef** (value object): a code integration and review artifact; an external collaboration identifier.
- **ConfigurationProfileSelection** (value object): profile type, profile id, and pinned version resolved from deployment configuration.

Git issues and pull requests are references and never substitutes for a project, specification, execution request, or execution session record.

## Data flow and failure behavior

1. An administrator registers a project and its primary repository; validation fails closed on missing or inconsistent references and rejects a duplicate slug or a repository already associated with another project.
2. An authorized execution request creates an execution record with project-scoped references.
3. Session status and evidence references update the record; writes without project identity are rejected.
4. Queries are filtered by project identity; ambiguous or missing identity returns an error rather than all projects.
5. A repository is detached only when it has no active executions and the project retains at least one repository; detachment keeps its canonical identity and history for re-association.

## Risks / Trade-offs

- [Over-modeling before execution exists] → Keep the model limited to named foundation concepts and defer transport and provider detail.
- [Multi-repository complexity arrives early] → Support one primary repository first but preserve the association model.
- [Cascade-delete temptation] → Require authorized removal and retention rules instead of implicit deletion.

## Migration Plan

1. Create the project registry and execution record tables through ordered migrations.
2. Register the first project and primary repository.
3. Enable execution record creation only after the execution contract change is accepted.
4. Backfill is unnecessary because no platform state exists yet.

## Open Questions

None. The lifecycle, identity, and repository-association decisions above resolve the prior questions.
