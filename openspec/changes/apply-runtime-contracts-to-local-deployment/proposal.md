# Proposal

## Why

`add-local-compose-deployment` must remain independently applicable, so it defines a standalone local deployment with a generic RabbitMQ broker and does not consume the platform-wide unprivileged runtime policy or the canonical RabbitMQ contract. That independence leaves a conformance gap: the deployment must eventually consume and implement those contracts without redefining them.

## What Changes

- Add `deployment-and-operations` requirements that make the local deployment consume and implement the host privilege independence, exception governance, host-security mutation prohibition, container containment, official-image privilege handling, runtime-profile, local-only exposure, privilege-independent persistence, runtime-selection, resource-limit, and evidence-classification requirements established by `establish-unprivileged-container-runtime-compatibility`.
- Add `deployment-and-operations` requirements that make the local deployment consume the canonical RabbitMQ contract established by `establish-canonical-rabbitmq-environment-contract` and owned by `local-messaging-environment`, including image reference and digest, durable volume, cookie ownership, process identity, entrypoint and initialization behavior, health semantics, operational commands, internal network connectivity, loopback-only host access, and integration-test reliability, without maintaining a second digest.
- Add requirements that record deployment runtime evidence separately for static/configuration, conventional Docker Engine, Docker Rootless, and Docker Desktop, keeping unavailable profiles pending and failed runtime tests distinct from unavailable environments.
- Add implementation tasks to align the existing local deployment assets, documentation, scripts, and tests to those contracts and to record the evidence.

This change does not modify the `add-local-compose-deployment` planning artifacts, the two `establish-*` changes, or any archived change. It is the complementary change applied after them.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `deployment-and-operations`: Adds local-deployment conformance requirements for the platform-wide unprivileged runtime policy, the canonical RabbitMQ contract, and the separation of deployment runtime-evidence levels.

## Impact

This change consumes `establish-unprivileged-container-runtime-compatibility`, `establish-canonical-rabbitmq-environment-contract`, and `add-local-compose-deployment`. The dependency direction is:

- `establish-unprivileged-container-runtime-compatibility` → `apply-runtime-contracts-to-local-deployment`
- `establish-canonical-rabbitmq-environment-contract` → `apply-runtime-contracts-to-local-deployment`
- `add-local-compose-deployment` → `apply-runtime-contracts-to-local-deployment`

This change must not be a prerequisite for any of those three. `add-local-compose-deployment` must remain applicable without this change and without the two `establish-*` changes.

The installed OpenSpec version exposes no supported cross-change dependency metadata, so the merge-order gate is manual: the three prerequisite changes must be reviewed, approved, and integrated before this change is implemented or integrated, and this change must not be archived as complete while any prerequisite remains unapproved or unintegrated.

Implementation later applies to the local Compose assets, Makefile targets, supporting scripts, setup documentation, compatibility metadata, and static/runtime tests. It does not introduce a new runtime abstraction, change the deployment architecture, or redefine the platform policy or RabbitMQ requirements.
