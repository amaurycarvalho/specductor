# Proposal

## Why

The canonical `local-messaging-environment` specification owns RabbitMQ requirements but does not define enough concrete configuration for reliable implementation. The RabbitMQ image, digest, host ports, loopback binding, network name, volume, cookie behavior, process identity, healthcheck execution identity, and integration-test access are currently spread across Compose, validation documentation, scripts, environment examples, and an untracked static test.

No existing file is explicitly declared authoritative for all concrete RabbitMQ environment settings. A future implementation agent must therefore search unrelated files, choose between duplicate values, or guess which copy is current. The independent cross-change review of `establish-unprivileged-container-runtime-compatibility` and `add-local-compose-deployment` blocked implementation for this reason.

## What Changes

- Extend `local-messaging-environment` with the normative RabbitMQ environment contract.
- Establish one version-controlled, non-secret authoritative configuration source for concrete RabbitMQ environment values.
- Define the exact contract schema, restricted parsing grammar, key-category control-character rules, fail-closed validation, duplicate/unknown-key handling, and shared loader semantics.
- Define operation-specific RabbitMQ secret presence and requiredness without requiring all managed secrets for every operation.
- Define enforceable precedence across the contract, `.env`, ambient environment, Compose interpolation, and command-line overrides; reject forbidden inherited managed values rather than silently removing them.
- Define one supported Compose wrapper with a strict typed argument allowlist, explicit service allowlist, no generic command or config-output passthrough, limited Hermes profile support, controlled child environment, canonical Compose selection, and deterministic repository-relative path resolution.
- Define a separate interactive all-volume reset operation with exact confirmation, and prohibit volume deletion through ordinary shutdown and other operations.
- Define the boundary between normative requirements, authoritative concrete configuration, secrets, runtime implementation, and verification evidence.
- Define image pinning and digest integrity, including image-update governance and prevention of independent digest drift.
- Define canonical Compose project, network, volume, mount, host binding, and port identity.
- Define internal network connectivity, loopback-only host exposure, persistence, fresh and existing Erlang cookie object/content behavior, process identity, PID 1 identity, official entrypoint behavior, healthcheck identity, and operational command identity.
- Define integration-test URL construction, exact component encoding, literal-percent and slash handling, missing-secret failure, mismatch detection, and secret redaction.
- Define a complete consumer inventory and a reconciliation strategy for every known duplicate configuration location and stale RabbitMQ network description.
- Document the manual integration gate for the two downstream changes and require a later planning step to reference that gate in both downstream changes.
- Add unchecked implementation, reconciliation, verification, and runtime-evidence tasks.

This planning change does not modify Compose, scripts, tests, documentation, environment files, canonical specifications, or existing active changes. It defines how those changes will establish and consume a single RabbitMQ authority.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `local-messaging-environment`: Adds the canonical RabbitMQ environment contract, authoritative configuration ownership, schema and parsing rules, operation-specific secret presence, precedence and override prevention, strict wrapper argument and path policy, separate confirmed volume reset, shared consumer loading, image and digest governance, network and volume identity, persistence, cookie object/content and process identity, integration-test construction, duplicate reconciliation, and downstream integration gate.

## Impact

This change is upstream of `establish-unprivileged-container-runtime-compatibility` and `add-local-compose-deployment`. The intended sequence is:

1. Review and approve this RabbitMQ contract change.
2. Integrate the canonical contract.
3. Reconcile the policy and deployment planning artifacts with the integrated contract.
4. Implement and integrate the unprivileged runtime policy.
5. Implement the local Compose deployment.
6. Perform runtime homologation.

A repository maintainer or designated architecture reviewer is responsible for checking this gate before authorizing downstream implementation or integration. The downstream changes must not define RabbitMQ concrete values independently, and neither may be archived or merged as complete while this contract remains unapproved or unintegrated.

A later authorized planning step must add an explicit reference to this gate in both downstream changes. No downstream implementation is authorized before that reconciliation.

The installed OpenSpec version has no supported cross-change dependency metadata. The gate is therefore manual, based on review and integration order, and must not be represented as automatically enforced by OpenSpec.

The change consumes existing RabbitMQ topology and reliability requirements without redefining them. It does not absorb unrelated platform security, deployment, or contribution policy. Existing uncommitted implementation and test work is preserved.
