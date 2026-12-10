# Design

## Context

The foundation selects Docker Compose as the initial deployment profile: a Control Plane service, an execution provisioner service, PostgreSQL, persistent volumes, health checks, and documented networks. `docs/misc/versioning-policy.md` defines upgrade and rollback, and `docs/misc/data-retention-and-recovery.md` defines recovery objectives. This change makes a published release runnable from versioned assets.

## Goals / Non-Goals

**Goals:**

- Provide a runnable Compose profile and deployment bundle for a supported release.
- Keep configuration and secrets external.
- Expose health and observability without secrets.
- Document backup, restore, upgrade, and rollback.
- Publish compatibility metadata.

**Non-Goals:**

- Implement remote or Kubernetes deployment.
- Define release publication and CI, which belong to the release-distribution change.
- Bundle client-project configuration.

## Decisions

### 1. The bundle is the runnable unit

A release ships a deployment bundle containing the Compose file, an example external configuration template, and compatibility metadata. Images are pulled by version tag and digest. Operators never clone source. This follows `release-distribution` and the operation scenario `Running a local release`.

### 2. Persistent state is named and separated

PostgreSQL and retained evidence use named volumes separate from temporary execution workspaces. Temporary data uses disposable storage. This separation implements the retention classes and makes backup target specific.

### 3. Configuration is external and versioned

The deployment reads configuration and secret references from external sources. A configuration schema version is declared and checked against the platform. Secret values come from the external secret source, never from the bundle.

### 4. Health is explicit

Each service exposes a documented health signal and dependency checks. Health output identifies availability and execution status without secret values. Observability retains references, not secret values.

### 5. Upgrade and rollback are backup-first

Upgrade applies the target bundle, configuration schema, and ordered migrations; rollback restores the last verified backup and redeploys the previous image digest and bundle. This mirrors the versioning policy.

## Deployment topology

- **control-plane**: API and lifecycle coordination; depends on PostgreSQL.
- **provisioner**: restricted provisioning boundary; mounts only project-scoped volumes.
- **postgres**: persistent platform state and audit.
- **volumes**: `platform-data` and `retained-evidence` persistent; `workspaces` disposable.
- **networks**: a control network and project-scoped execution network.

## Failure behavior

- A failed dependency health check surfaces a degraded state rather than silent failure.
- A failed migration stops the platform and requires restore.
- A missing external configuration fails startup with a clear, non-secret error.
- Temporary volumes can be dropped and recreated without affecting authoritative state.

## Risks / Trade-offs

- [PostgreSQL raises local setup cost] → Ship a Compose profile and backup/restore guidance.
- [Bundle drift from images] → Bind bundle version to the release record and image digest.
- [Operators edit bundles to add secrets] → Document external secret injection and validate configuration at startup.

## Migration Plan

1. Author the Compose profile, bundle template, and compatibility metadata.
2. Implement health checks and external configuration loading.
3. Validate a start from the bundle in a clean environment.
4. Validate the backup/restore and upgrade/rollback procedures.
