# Proposal

## Why

The foundation defines Docker Compose as the initial local deployment profile but does not define the runnable assets, service separation, operational behavior, or compatibility metadata that let an operator start and recover a published release. Without this change, the first deployment would depend on cloning source, undocumented manual setup, or a topology that collapses the Control Plane, orchestration runtime, and privileged provisioning into one boundary.

## What Changes

- Introduce the `local-deployment` capability.
- Define a versioned Docker Compose profile with Control Plane, orchestration runtime, restricted provisioner, ephemeral execution containers, PostgreSQL, persistent storage, networks, and external configuration.
- Preserve the Control Plane and Execution Plane separation, with no container-management privileges for the orchestration runtime.
- Use PostgreSQL as the official persistence backend from the beginning.
- Define data treatment, health signals, observability, container lifecycle, service dependencies, backup/restore, and upgrade/rollback behavior.
- Define compatibility metadata linking the platform image, deployment bundle, schema, and configuration versions.
- Preserve a deployment model that evolves to VPS or cloud without a fundamental redesign while keeping Docker Compose as the initial profile.

## Capabilities

### New Capabilities

- `local-deployment`: Defines runnable versioned Docker Compose deployment assets, component separation, operational health, external configuration, data treatment, backup/restore, and compatibility metadata.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for the local deployment profile. It depends on `add-restricted-execution-provisioning` and `add-control-plane-orchestration`, and consumes the versioning policy in `docs/misc/versioning-policy.md` and the retention guidance in `docs/misc/data-retention-and-recovery.md`.
