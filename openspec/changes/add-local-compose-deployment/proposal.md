# Proposal

## Why

The foundation defines Docker Compose as the initial local deployment profile but does not define the runnable assets, service separation, operational behavior, or compatibility metadata that let an operator start and recover a published release. Without this change, the first deployment would depend on cloning source, undocumented manual setup, or a topology that collapses the Control Plane, orchestration runtime, and privileged provisioning into one boundary.

The deployment must also consume the platform-wide unprivileged runtime requirements established by `establish-unprivileged-container-runtime-compatibility`. It must implement those requirements in the deployment assets rather than redefining the platform security policy.

## What Changes

- Introduce the `local-deployment` capability.
- Consume the host privilege independence, exception governance, host-security mutation prohibition, container containment, runtime profile, Docker Compose compatibility, persistence, port exposure, resource-limit, and evidence requirements established by `establish-unprivileged-container-runtime-compatibility`.
- Define a versioned Docker Compose profile with Control Plane, orchestration runtime, restricted provisioner, ephemeral execution containers, PostgreSQL, RabbitMQ as a separate broker service, persistent storage, networks, and external configuration.
- Preserve the Control Plane and Execution Plane separation, with no container-management privileges for the orchestration runtime.
- Use PostgreSQL as the official persistence backend from the beginning and keep it authoritative while RabbitMQ provides transport.
- Consume the canonical `local-messaging-environment` RabbitMQ image/digest, durable volume, cookie and process-identity behavior, initialization and health behavior, integration-test contract, internal network connectivity, and loopback-only AMQP/management host exposure; externalize least-privilege broker credentials.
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

This change adds a capability specification, design, and implementation tasks for the local deployment profile, including RabbitMQ as a separate broker service. It depends on `establish-unprivileged-container-runtime-compatibility` for the platform-wide host privilege independence, exception governance, container containment, runtime profile, Compose compatibility, persistence, port exposure, resource-limit, and evidence requirements. The dependency direction is `establish-unprivileged-container-runtime-compatibility` → `add-local-compose-deployment`; this change must not be a prerequisite for establishing that policy.

This change is downstream of the policy and must not be implemented or integrated before that policy is reviewed, approved, and integrated. It must not be archived or merged as complete while the policy remains unapproved or unintegrated. OpenSpec currently has no supported cross-change dependency metadata, so this merge-order gate is manual and must be enforced during review and task sequencing.

It also depends on `add-local-rabbitmq-messaging-infrastructure` for the real local broker service, adapter, and broker validation; on `add-restricted-execution-provisioning` and `add-control-plane-orchestration` for the provisioning and messaging contracts; and on the corrected orchestration authorization, concurrency, and messaging changes for the final component behavior. It consumes the versioning policy in `docs/misc/versioning-policy.md`, the retention guidance in `docs/misc/data-retention-and-recovery.md`, and the RabbitMQ-specific requirements owned by `local-messaging-environment`, including the canonical internal network, loopback-only host access, image/digest, volume, cookie, process identity, initialization, health, and integration-test contract. It must not redefine those RabbitMQ requirements or maintain a second independent image digest.
