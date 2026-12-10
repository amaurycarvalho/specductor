# Design

## Context

The foundation defines Project, Repository, Execution Request, Execution Session, Workspace, Specification, Git Issue, and Pull Request as distinct concepts. This change specifies how registration and the governed execution record domain persist those concepts. It builds on `openspec/changes/establish-specductor-foundation/specs/project-isolation/spec.md` and `docs/adrs/0001-control-plane-execution-plane.md`.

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

## Domain model

- **Project** (aggregate root): identity, display name, configuration references, policy references, lifecycle state.
- **Repository** (entity): identity, provider reference, default branch, primary flag; belongs to one Project.
- **ExecutionRequest** (entity): authorized intent, project and repository references, capability references.
- **ExecutionSession** (entity): bounded run, status, workspace reference, specification reference, evidence references.
- **Workspace** and **Specification** references: external identifiers resolved by other capabilities.
- **GitIssueRef** and **PullRequestRef** (value objects): external collaboration identifiers.

## Data flow and failure behavior

1. An administrator registers a project and its primary repository; validation fails closed on missing or inconsistent references.
2. An authorized execution request creates an execution record with project-scoped references.
3. Session status and evidence references update the record; writes without project identity are rejected.
4. Queries are filtered by project identity; ambiguous or missing identity returns an error rather than all projects.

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

- Which configuration and policy reference types are required for the first registration profile?
- Should repository transfer between projects be supported in the first implementation or deferred?
