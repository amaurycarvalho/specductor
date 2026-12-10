# Proposal

## Why

The foundation defines Docker Compose as the initial local deployment profile but does not define the runnable assets, operational behavior, or compatibility metadata that let an operator start and recover a published release. Without this change, the first deployment would depend on cloning source or on undocumented manual setup.

## What Changes

- Introduce the `local-deployment` capability.
- Define a versioned Docker Compose profile with Control Plane, provisioner, PostgreSQL, persistent storage, networks, and external configuration.
- Define health signals, observability, backup/restore, and upgrade/rollback behavior.
- Define compatibility metadata linking the platform image, deployment bundle, schema, and configuration versions.

## Capabilities

### New Capabilities

- `local-deployment`: Defines runnable versioned Docker Compose deployment assets, operational health, external configuration, backup/restore, and compatibility metadata.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for the local deployment profile. It depends on `add-restricted-execution-provisioning` and consumes the versioning policy in `docs/misc/versioning-policy.md` and the retention guidance in `docs/misc/data-retention-and-recovery.md`.
