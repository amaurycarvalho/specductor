# Proposal

## Why

SpecDuctor currently documents and partially implements local container services that can run without host root privileges, but the repository has no canonical requirement for host privilege independence and no acceptance criteria for rootless, authorized conventional, or Docker Desktop operation.

Without a platform-wide policy, future deployment components, installation procedures, development tooling, scripts, and runtime integrations can reintroduce requirements for host root, `sudo`, membership in the privileged `docker` group, unrestricted Docker socket access, host-specific UID/GID values, privileged containers, or non-loopback service exposure. The independent review blocked the current implementation because no OpenSpec change owned these requirements, their evidence levels, or the identified corrections.

## What Changes

- Establish host privilege independence as a canonical SpecDuctor requirement.
- Define platform-wide governance for justified, scoped, approved exceptions that evaluate less-privileged alternatives.
- Prohibit automatic changes to host permissions, groups, daemon configuration, ownership, or equivalent security settings.
- Define supported local container runtime profiles: Docker Rootless on Linux, conventional Docker Engine on Linux with an authorized daemon connection, and Docker Desktop on Windows and macOS.
- Extend containment requirements to platform service containers without weakening or duplicating execution-workload containment.
- Require loopback-only exposure for every local-only service and validation of every published port.
- Require runtime-managed persistent storage that does not depend on host directory ownership changes and preserves existing data.
- Require consistent Docker CLI and Compose selection, accurate context and `DOCKER_HOST` guidance, explicit Compose v1/v2 limitations, and separation of cgroup prerequisites from actual resource-limit enforcement.
- Define separate evidence levels for static validation, configuration validation, rootful runtime verification, rootless runtime verification, and Docker Desktop runtime verification.
- Add specification deltas for `platform-security-governance` and `deployment-and-operations`.
- Add unchecked implementation tasks covering the existing uncommitted compatibility work, the review corrections, policy-level evidence, and downstream conformance mapping. Deployment runtime evidence remains owned by the deployment change.

This planning change does not implement or alter code, Compose configuration, scripts, tests, existing documentation, migrations, persistent volumes, images, or versions. Those changes remain in the working tree and are represented by unchecked tasks.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `platform-security-governance`: Adds host privilege independence, platform-wide exception governance, and unprivileged platform service containment.
- `deployment-and-operations`: Adds supported runtime profiles, local-only network exposure, privilege-independent persistence, runtime selection and Compose compatibility, and compatibility evidence levels.

## Impact

This change applies to current and future deployment components, installation and setup procedures, development tooling, scripts, and runtime integrations. It consumes the existing execution-containment requirements without replacing them and extends the local messaging environment's existing loopback requirement to all local-only services and all published ports.

`add-local-compose-deployment` consumes this change. The dependency direction is `establish-unprivileged-container-runtime-compatibility` → `add-local-compose-deployment`: the deployment change must map and implement these requirements, and this change must not depend on the deployment change. The deployment must not redefine the platform-wide policy or the RabbitMQ requirements owned by `local-messaging-environment`.

This change is the merge-order prerequisite. It must be reviewed, approved, and integrated before the deployment change is implemented or integrated, and the deployment change must not be archived or merged as complete while this policy remains unapproved or unintegrated. The installed OpenSpec version has no supported cross-change dependency metadata, so this gate is enforced manually through review and task sequencing rather than automatically by OpenSpec.

The existing uncommitted Docker Rootless compatibility implementation is preserved. No container image, version, digest, persistent volume, security boundary, or application architecture change is introduced by this planning change.
