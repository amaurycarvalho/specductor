# Tasks

## 1. Deployment assets

- [ ] 1.1 Author the Docker Compose profile with control-plane, orchestrator, restricted provisioner, ephemeral execution containers, PostgreSQL, named volumes, and documented networks; verify a clean start from the bundle without cloning source.
- [ ] 1.2 Verify the orchestrator has no Docker daemon or `/var/run/docker.sock` access and that provisioning runs only through the provisioner.
- [ ] 1.3 Verify PostgreSQL is the only persistence backend and that ordered migrations run from an empty database.
- [ ] 1.4 Author the deployment-bundle configuration template and compatibility metadata (platform version, bundle version, schema versions, configuration schema version); verify the metadata matches the release record.
- [ ] 1.5 Implement external configuration and secret-reference loading; verify no secret value or environment-specific path is required in image or bundle.
- [ ] 1.6 Add RabbitMQ as a separate service using the canonical `local-messaging-environment` image reference and digest, dedicated broker data volume, health check, ordered startup, and restart policy; verify durable queues survive a broker restart and the platform image does not embed the broker.
- [ ] 1.7 Connect RabbitMQ to the internal network for service-to-service communication, publish the canonical AMQP and management host access required by `local-messaging-environment` only on loopback, and externalize scoped least-privilege credentials per component; verify no RabbitMQ interface is exposed on a non-loopback or public host address.
- [ ] 1.8 Record the required RabbitMQ version in compatibility metadata consistent with `local-messaging-environment`; verify it matches the release record and does not create a second image digest.

## 2. Operations

- [ ] 2.1 Implement health signals for platform and dependencies; verify a dependency outage surfaces a degraded state without secret values.
- [ ] 2.2 Implement observability for execution status and failures; verify logs and metrics expose references, not secret values.
- [ ] 2.3 Implement declared service dependencies, ordered startup, health-gated readiness, and graceful shutdown; verify execution containers remain ephemeral.
- [ ] 2.4 Document and test backup, restore, upgrade, and rollback following `docs/misc/versioning-policy.md`; verify authoritative state is recovered.
- [ ] 2.5 Verify the platform degrades gracefully when the broker is unavailable: authoritative state and Outbox records persist, consumers reconnect, and pending Outbox records publish after the broker returns.
- [ ] 2.6 Expose broker availability, queue depth, dead-letter volume, and consumer connectivity without secrets, and document broker data backup, restore, and recreation consistent with authoritative PostgreSQL state.

## 3. Validation

- [ ] 3.1 Validate the same release in two configurations without rebuilding the image; verify each uses its own external configuration.
- [ ] 3.2 Verify the component contracts, including the broker dependency and messaging contract, remain stable for a future VPS or cloud profile without introducing Kubernetes.
- [ ] 3.3 Verify RabbitMQ clustering, quorum queues, federation, and multi-region messaging are not required for the MVP.
- [ ] 3.4 Run `openspec validate add-local-compose-deployment --strict` and verify the change validates.

## 4. Unprivileged runtime integration

Tasks 4.2–4.9 begin only after task 4.1 establishes the policy conformance baseline and confirms the upstream policy is approved and integrated.

- [ ] 4.1 Perform implementation-time conformance baseline: confirm `establish-unprivileged-container-runtime-compatibility` is reviewed, approved, and integrated; map each applicable requirement to this change's specification, design decisions, and implementation tasks; and record any exception under the platform-wide exception-governance requirement with its justification, scope, operational consequences, authorized approval, and less-privileged alternatives review. This change owns implementation-time conformance verification.
- [ ] 4.2 Implement host privilege independence and prohibit automatic host-security mutations across Compose assets, Makefile targets, scripts, setup documentation, and tests; verify no `sudo`, mandatory `docker` group, permission change, group change, ownership change, daemon configuration change, or equivalent host-security mutation is required, and add a static regression guard where appropriate.
- [ ] 4.3 Implement container containment for all platform and support services: no privileged mode, Docker socket mount, unnecessary capability, host networking, host-specific UID/GID injection, or permanent root execution of an application service; preserve official entrypoints and their privilege-dropping behavior.
- [ ] 4.4 Document the supported conventional Docker Engine, Docker Rootless, and Docker Desktop profiles, including daemon access, subordinate UID/GID mappings, cgroup prerequisites, and the fact that Docker Rootless is not the only supported profile.
- [ ] 4.5 Ensure consistent Docker CLI and Compose selection across Makefile targets and scripts; document Docker context and `DOCKER_HOST` behavior for Compose v1 and v2; document Compose v1 ignored `deploy.resources.limits` behavior and the supported CPU and memory enforcement path.
- [ ] 4.6 Define every local-only service host port on loopback, including the canonical RabbitMQ AMQP and management access required by `local-messaging-environment`, and add static validation that inspects every published port and rejects non-loopback or privileged host bindings.
- [ ] 4.7 Define named-volume persistence without host directory ownership changes; preserve existing data across restarts and document the backup/restore path when switching between separate daemon storage roots.
- [ ] 4.8 Consume the complete RabbitMQ contract owned by `local-messaging-environment` without redefining it: canonical image reference and digest, durable volume and persistence, cookie ownership and permissions, process identity, official entrypoint and initialization behavior, healthcheck identity and semantics, operational commands, internal network connectivity, loopback-only host access, and integration-test reliability. Reference the canonical digest instead of maintaining a second copy.
- [ ] 4.9 Define how this deployment consumes and classifies the evidence requirements from `establish-unprivileged-container-runtime-compatibility` and `deployment-and-operations`. This task defines classification and consumption only; it does not record evidence or claim runtime verification.

## 5. Runtime compatibility evidence

Tasks 5.1–5.4 begin only after tasks 4.1–4.9 and static validation are complete; tasks 5.2–5.4 begin only after task 5.1. If a required runtime environment is unavailable, the task remains unchecked, the missing tooling, permissions, or infrastructure is recorded as an evidence limitation, and static inspection or OpenSpec validation is not substituted for runtime verification. A failed runtime test is recorded separately from an unavailable environment. Do not bypass host security or permission restrictions to obtain evidence.

- [ ] 5.1 After tasks 4.1–4.9, record the actual static and configuration evidence for the deployment: Compose configuration validation, every-port validation, named volumes, official entrypoints, and the canonical `local-messaging-environment` RabbitMQ image digest referenced without duplication. Do not define evidence classification here and do not claim runtime compatibility.
- [ ] 5.2 After task 5.1, record conventional Docker Engine runtime evidence for the deployment, covering applicable PostgreSQL startup, health, connectivity, migrations, and persistence; RabbitMQ startup, health, initialization, process identity, restart, persistence, real-broker integration through the canonical loopback host access, and loopback-only exposure; and Hermes readiness and homologation when enabled. Leave unchecked and record the limitation when a usable conventional daemon is unavailable.
- [ ] 5.3 After task 5.1, record Docker Rootless runtime evidence for the deployment, covering the same services as task 5.2 plus cookie ownership, subordinate UID/GID mapping, cgroup delegation, actual resource-limit enforcement, and volume persistence. Leave unchecked and record the missing tooling, permissions, or infrastructure when the rootless environment is unavailable.
- [ ] 5.4 After task 5.1, record Docker Desktop runtime evidence for the deployment on Windows or macOS, including platform-specific volume and networking behavior and the same applicable service checks. Leave unchecked and record the limitation when Docker Desktop evidence is unavailable.
