# Proposal

## Why

The foundation defines Docker Compose as the initial local deployment profile but does not define the runnable assets, service separation, operational behavior, or compatibility metadata that let an operator start and recover a published release. Without this change, the first deployment would depend on cloning source, undocumented manual setup, or a topology that collapses the Control Plane, orchestration runtime, and privileged provisioning into one boundary.

## What Changes

- Introduce the `local-deployment` capability.
- Define a versioned Docker Compose profile with Control Plane, orchestration runtime, restricted provisioner, ephemeral execution containers, PostgreSQL, RabbitMQ as a separate broker service, persistent storage, networks, and external configuration.
- Preserve the Control Plane and Execution Plane separation, with no container-management privileges for the orchestration runtime.
- Use PostgreSQL as the official persistence backend from the beginning and keep it authoritative while RabbitMQ provides transport.
- Add RabbitMQ as a separate broker service with a pinned image and digest, durable volume, health and restart behavior, internal network connectivity, loopback-only AMQP/management host exposure, and externalized least-privilege credentials.
- Define broker health, startup, restart, backup, recovery, and graceful-unavailability behavior, including publication of pending Outbox records when the broker returns.
- Define data treatment, health signals, observability, container lifecycle, service dependencies, backup/restore, and upgrade/rollback behavior.
- Define compatibility metadata linking the platform image, deployment bundle, schema, and configuration versions.
- Preserve a deployment model that evolves to VPS or cloud without a fundamental redesign while keeping Docker Compose as the initial profile.

## Capabilities

### New Capabilities

- `local-deployment` (proposed capability delta): Defines runnable versioned Docker Compose deployment assets, component separation, the RabbitMQ broker service, operational health, external configuration, data treatment, backup/restore, and compatibility metadata. It becomes canonical only through the normal approved integration process.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for the local deployment profile, including RabbitMQ as a separate broker service. It defines deployment topology and operations only; platform-wide runtime policy and canonical RabbitMQ conformance are handled by complementary changes that consume this deployment and are not prerequisites for it.

It also depends on `add-local-rabbitmq-messaging-infrastructure` for the real local broker service, adapter, and broker validation; on `add-restricted-execution-provisioning` and `add-control-plane-orchestration` for the provisioning and messaging contracts; and on the corrected orchestration authorization, concurrency, and messaging changes for the final component behavior. It consumes the versioning policy in `docs/misc/versioning-policy.md` and the retention guidance in `docs/misc/data-retention-and-recovery.md`.
