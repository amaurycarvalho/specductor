# Tasks

## 1. Conformance baseline

- [ ] 1.1 Confirm `add-local-compose-deployment`, `establish-canonical-rabbitmq-environment-contract`, and `establish-unprivileged-container-runtime-compatibility` are reviewed, approved, and integrated before starting. Verify that `add-local-compose-deployment` is applicable without this change and without the two `establish-*` changes, and record the manual merge-order gate.
- [ ] 1.2 Map each applicable unprivileged runtime requirement and each canonical RabbitMQ requirement to the local deployment specification, design decisions, assets, and tasks. Record any exception under the platform-wide exception-governance requirement with its justification, scope, operational consequences, authorized approval, and less-privileged alternatives review.
- [ ] 1.3 Run `openspec validate apply-runtime-contracts-to-local-deployment --strict` and validate the affected canonical specifications.

## 2. Unprivileged runtime conformance

- [ ] 2.1 Implement host privilege independence and prohibit automatic host-security mutations across Compose assets, Makefile targets, scripts, setup documentation, and tests; verify no `sudo`, mandatory `docker` group, permission change, group change, ownership change, daemon configuration change, or equivalent host-security mutation is required, and add a static regression guard where appropriate.
- [ ] 2.2 Implement container containment for all platform and support services: no privileged mode, Docker socket mount, unnecessary capability, host networking, host-specific UID/GID injection, or permanent root execution of an application service; preserve official entrypoints and their privilege-dropping behavior.
- [ ] 2.3 Document the supported conventional Docker Engine, Docker Rootless, and Docker Desktop profiles, including daemon access, subordinate UID/GID mappings, cgroup prerequisites, and the fact that Docker Rootless is not the only supported profile.
- [ ] 2.4 Ensure consistent Docker CLI and Compose selection across Makefile targets and scripts; document Docker context and `DOCKER_HOST` behavior for Compose v1 and v2; identify Compose v2-only targets; document Compose v1 ignored `deploy.resources.limits` behavior and the supported CPU and memory enforcement path.
- [ ] 2.5 Define every local-only service host port on loopback and add static validation that inspects every published port and rejects non-loopback or privileged host bindings.
- [ ] 2.6 Define named-volume persistence without host directory ownership changes; preserve existing data across restarts and document the backup/restore path when switching between separate daemon storage roots.
- [ ] 2.7 Define how the deployment consumes and classifies the evidence requirements from `establish-unprivileged-container-runtime-compatibility` and `deployment-and-operations`. This task defines classification and consumption only; it does not record evidence or claim runtime verification.

## 3. Canonical RabbitMQ conformance

- [ ] 3.1 Replace the standalone broker values with the canonical RabbitMQ contract owned by `local-messaging-environment`: image reference and digest, durable volume, cookie ownership and permissions, process identity, official entrypoint and initialization behavior, healthcheck identity and semantics, operational commands, internal network connectivity, loopback-only host access, and integration-test reliability. Reference the canonical digest instead of maintaining a second copy.
- [ ] 3.2 Update deployment compatibility metadata and documentation to record the required RabbitMQ version consistently with the canonical contract and the release record.
- [ ] 3.3 Verify broker unavailability, durable-queue restart, and Outbox recovery behavior still hold after the canonical alignment, and verify no RabbitMQ interface is published on a non-loopback or public host address.

## 4. Deployment runtime evidence

Tasks 4.2–4.4 begin only after task 4.1 and static validation are complete, and only after tasks 2.x and 3.x are complete. If a required runtime environment is unavailable, the task remains unchecked, the missing tooling, permissions, or infrastructure is recorded as an evidence limitation, and static inspection or OpenSpec validation is not substituted for runtime verification. A failed runtime test is recorded separately from an unavailable environment.

- [ ] 4.1 Record the actual static and configuration evidence for the aligned deployment: Compose configuration validation, every-port validation, host-security and containment inspection, named volumes, official entrypoints, and the canonical RabbitMQ image digest referenced without duplication. Do not claim runtime compatibility.
- [ ] 4.2 Record conventional Docker Engine runtime evidence covering PostgreSQL startup, health, connectivity, migrations, and persistence; RabbitMQ startup, health, initialization, process identity, restart, persistence, real-broker integration through the canonical loopback host access, and loopback-only exposure; and Hermes readiness and homologation when enabled. Leave unchecked and record the limitation when a usable conventional daemon is unavailable.
- [ ] 4.3 Record Docker Rootless runtime evidence covering the same services as task 4.2 plus cookie ownership, subordinate UID/GID mapping, cgroup delegation, actual resource-limit enforcement, and volume persistence. Leave unchecked and record the missing tooling, permissions, or infrastructure when the rootless environment is unavailable.
- [ ] 4.4 Record Docker Desktop runtime evidence on Windows or macOS, including platform-specific volume and networking behavior and the same applicable service checks. Leave unchecked and record the limitation when Docker Desktop evidence is unavailable.

## 5. Dependency and archive ownership

- [ ] 5.1 Confirm this change is complementary and applied after `add-local-compose-deployment` and both `establish-*` changes, and that none of them depends on this change.
- [ ] 5.2 Confirm that no archived OpenSpec change was modified or reopened by this work beyond the normal delta synchronization performed at archive time.
