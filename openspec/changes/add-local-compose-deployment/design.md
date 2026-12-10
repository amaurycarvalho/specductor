# Design

## Context

The foundation selects Docker Compose as the initial deployment profile: a Control Plane service, an execution provisioner service, PostgreSQL, persistent volumes, health checks, and documented networks. `docs/misc/versioning-policy.md` defines upgrade and rollback, and `docs/misc/data-retention-and-recovery.md` defines recovery objectives. This change makes a published release runnable from versioned assets.

This change is the primary owner of local deployment topology, service boundaries, persistence, volumes, configuration, operations, and future deployment portability. It consumes the Control Plane–orchestration contract from `add-control-plane-orchestration` and the provisioning boundary from `add-restricted-execution-provisioning`.

## Goals / Non-Goals

**Goals:**

- Provide a runnable Compose profile and deployment bundle for a supported release.
- Preserve the separation between Control Plane, orchestration runtime, provisioning, and execution containers.
- Use PostgreSQL as the official persistence backend from the beginning.
- Keep configuration and secrets external.
- Expose health and observability without secrets.
- Document backup, restore, upgrade, and rollback.
- Preserve a deployment model that evolves to VPS or cloud without a fundamental redesign.
- Publish compatibility metadata.

**Non-Goals:**

- Implement remote or Kubernetes deployment.
- Introduce Kubernetes without a demonstrated requirement.
- Define release publication and CI, which belong to the release-distribution change.
- Bundle client-project configuration.

## Decisions

### 1. The bundle is the runnable unit

A release ships a deployment bundle containing the Compose file, an example external configuration template, and compatibility metadata. Images are pulled by version tag and digest. Operators never clone source. This follows `release-distribution` and the operation scenario `Running a local release`.

### 2. Deployment preserves the Control Plane and Execution Plane separation

The Compose profile keeps distinct boundaries for Control Plane services, the orchestration runtime (initially Hermes), the restricted provisioner, execution containers, PostgreSQL persistence, workspace and temporary execution data, credentials and secrets, and logs and operational data. Collapsing these into one privileged service was rejected because it would break the authority and trust boundaries defined by the foundation and provisioning changes.

### 3. A single orchestration runtime may serve multiple projects

The initial profile runs one orchestration runtime that can serve multiple projects when isolation requirements are met. One orchestration container per project is not a default assumption. The runtime receives no container-management privileges; it requests execution through the Control Plane and the restricted provisioner.

### 4. Persistent state is named and separated

PostgreSQL and retained evidence use named volumes separate from temporary execution workspaces. Temporary data uses disposable storage. This separation implements the retention classes and makes the backup target specific.

### 5. PostgreSQL is the only persistence backend

PostgreSQL is the official persistence backend from the beginning for development, tests, and deployment. An initial SQLite implementation followed by a future PostgreSQL migration was rejected because it would create two data models and an avoidable migration risk.

### 6. Configuration is external and versioned

The deployment reads configuration and secret references from external sources. A configuration schema version is declared and checked against the platform. Secret values come from the external secret source, never from the bundle.

### 7. Health is explicit

Each service exposes a documented health signal and dependency checks. Health output identifies availability and execution status without secret values. Observability retains references, not secret values.

### 8. Upgrade and rollback are backup-first

Upgrade applies the target bundle, configuration schema, and ordered migrations; rollback restores the last verified backup and redeploys the previous image digest and bundle. This mirrors the versioning policy.

### 9. The initial profile is one profile of a portable product

The Docker Compose profile is the first deployment profile, not a separate product. The same logical component contracts carry to VPS or cloud deployment with environment-specific storage, networking, authentication, secrets, backups, administration, and capacity. Kubernetes is deferred until a demonstrated requirement exists.

## Deployment topology

- **control-plane**: API and lifecycle coordination; depends on PostgreSQL.
- **orchestrator**: the orchestration runtime, initially Hermes Agent; serves multiple projects under enforced isolation; has no container-management privileges.
- **provisioner**: restricted provisioning boundary; the only component that creates and manages execution containers; mounts only project-scoped volumes.
- **execution containers**: ephemeral, provisioner-managed workloads; not part of the long-running Compose service set.
- **postgres**: persistent platform state and audit.
- **volumes**: `platform-data` and `retained-evidence` persistent; `workspaces` disposable.
- **networks**: a control network and project-scoped execution network.

## Data and operations treatment

| Concern | Expected treatment |
| --- | --- |
| Persistent platform state | PostgreSQL in a named volume; backed up and restored as authoritative state |
| Temporary execution data | Disposable workspace storage; dropped and recreated without affecting authoritative state |
| Workspace storage | Project-scoped, provisioner-managed, ephemeral per execution, cleaned deterministically |
| Configuration externalization | External files and environment-specific values with a declared schema version; never baked into images or bundles |
| Health checks | Documented per-service health signals and dependency checks without secret values |
| Logging and observability | References and operational data retained; secret values redacted |
| Backup and restore | Documented backup of persistent state and retained evidence; restore is the rollback path |
| Container lifecycle | Declared service dependencies, ordered startup, health-gated readiness, and graceful shutdown |
| Service dependencies and startup | Control Plane waits for PostgreSQL readiness; provisioning and orchestration health are observable |
| Version compatibility and upgrades | Compatibility metadata links platform image, bundle, schema, and configuration versions |

## Failure behavior

- A failed dependency health check surfaces a degraded state rather than silent failure.
- A failed migration stops the platform and requires restore.
- A missing external configuration fails startup with a clear, non-secret error.
- Temporary volumes can be dropped and recreated without affecting authoritative state.
- An orchestration runtime outage does not lose persisted execution state; recovery follows `add-control-plane-orchestration`.

## Risks / Trade-offs

- [PostgreSQL raises local setup cost] → Ship a Compose profile and backup/restore guidance.
- [Bundle drift from images] → Bind bundle version to the release record and image digest.
- [Operators edit bundles to add secrets] → Document external secret injection and validate configuration at startup.
- [Orchestration runtime gains container control] → Keep it out of the Docker socket and route all provisioning through the restricted provisioner.
- [Local topology diverges from remote] → Keep component contracts stable and isolate environment-specific concerns.

## Migration Plan

1. Author the Compose profile, bundle template, and compatibility metadata.
2. Implement health checks and external configuration loading.
3. Validate a start from the bundle in a clean environment.
4. Validate the backup/restore and upgrade/rollback procedures.
5. Verify the orchestration runtime has no container-management privileges and multi-project isolation holds.
