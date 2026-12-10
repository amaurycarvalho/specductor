# Design

## Context

The foundation keeps GitHub Issues and pull requests as collaboration integrations and states that neither a GitHub label nor an agent report alone proves a governed transition. `docs/misc/github-integration-permissions.md` defines minimum scopes and evidence. This change defines the first integration.

## Goals / Non-Goals

**Goals:**

- Link issues and pull requests to project records.
- Preserve specification and platform lifecycle authority.
- Use minimum, project-scoped credentials.
- Reconcile idempotently and retry failures.

**Non-Goals:**

- Implement repository branch protection or CI workflows, which belong to the contribution-workflow and release-distribution changes.
- Make GitHub the source of truth for any lifecycle state.
- Support multiple version-control providers beyond the integration boundary.

## Decisions

### 1. References, not authority

The platform stores issue and pull-request identifiers as external references on projects and execution records. GitHub events are evidence. A label, check, or merge can inform a decision but cannot, by itself, advance platform state.

### 2. GitHub App with short-lived installation tokens

A GitHub App provides installation tokens scoped to one repository and short lifetime. Long-lived personal access tokens are rejected for the default flow. Tokens are injected only into the authorized environment from the external secret source.

### 3. Outbound reporting is optional and non-authoritative

The platform may post governed status to GitHub for visibility, but the report is derived from platform state. GitHub edits or labels do not write back as authority. This avoids a bidirectional state machine with two owners.

### 4. Reconciliation is idempotent

Each reconciliation computes the desired links and status from platform state and applies only the difference. Repeating it yields the same result. Failures are recorded and retried, not silently dropped.

### 5. Provider boundary exists for replacement

The integration sits behind a version-control provider boundary so a different provider can replace GitHub without changing project or execution records. Only genuinely replaceable seams get an abstraction.

## Interfaces and failure behavior

- **Authenticate(project):** resolves a project-scoped installation token reference.
- **Link(reference):** records an external issue or pull-request reference.
- **Report(status):** posts governed status, best effort.
- **Reconcile(project):** idempotently aligns links and reports.
- Authentication or rate-limit failures are recorded and retried with backoff. A missing scope is reported as a configuration error, not bypassed.

## Risks / Trade-offs

- [Accidental authority inversion] → Never derive platform state from Git events; use evidence only.
- [Scope creep] → Enforce the documented minimum scopes; additions need a justified change.
- [Rate limits] → Idempotent reconciliation with backoff.
- [Credential exposure] → Short-lived, project-scoped tokens with redaction.

## Migration Plan

1. Register the GitHub App and document installation.
2. Implement linking and read-only reconciliation.
3. Enable optional governed status reporting.
4. Verify against a fictitious test repository with no client data.
