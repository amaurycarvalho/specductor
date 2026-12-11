# Design

## Context

The platform already treats container runtimes as an execution boundary and already requires loopback exposure for the local RabbitMQ environment. It does not yet state that operating SpecDuctor itself must not require host administrative privilege. The current local Compose services, documentation, and static compatibility checks demonstrate part of the intended behavior, but they are not owned by any OpenSpec change and have no evidence model for rootless, conventional, or Docker Desktop operation.

The independent review blocked the existing uncommitted implementation for that missing ownership and identified documentation, test, and tooling corrections. This change defines the missing policy and acceptance criteria without modifying the existing implementation during the planning step.

## Goals / Non-Goals

**Goals:**

- Establish host privilege independence as a canonical, platform-wide security requirement.
- Define platform-wide exception governance with authorized approval and less-privileged alternatives.
- Define supported container runtime profiles and their evidence requirements.
- Extend containment and persistence requirements to local platform services without weakening execution containment.
- Require loopback-only exposure for every local-only service and every published port.
- Make Docker CLI, Compose, daemon selection, context, `DOCKER_HOST`, cgroup, and resource-limit behavior explicit.
- Separate static, configuration, rootful, rootless, and Docker Desktop evidence.
- Represent the existing uncommitted work and every review finding as unchecked tasks with clear ownership.

**Non-Goals:**

- Implement or modify Compose services, Makefile targets, scripts, tests, documentation outside this change, migrations, images, or volumes.
- Claim Docker Rootless or Docker Desktop runtime compatibility before runtime evidence exists.
- Depend on downstream deployment implementation for this policy change to complete.
- Replace the existing execution-workload containment contract.
- Duplicate the existing RabbitMQ loopback requirement.
- Implement or modify the deployment change's code; only its planning artifacts may record the dependency and requirement consumption. Do not modify any archived change.
- Introduce a new container runtime abstraction or deployment architecture.

## Decisions

### 1. Host privilege independence is a security-governance requirement

The platform-wide policy belongs in `platform-security-governance`, not only in local deployment. The policy governs installation procedures, development tooling, scripts, runtime integrations, and future deployment components. It states that SpecDuctor may rely on a container runtime daemon but must not require host root, `sudo`, privileged group membership, or automatic weakening of host security.

Conventional Docker socket access can be root-equivalent. Documentation must state that risk rather than presenting the `docker` group as an unqualified convenience.

Exceptions are governed by this platform-wide policy, not by individual deployments. An exception requires a documented justification, explicit scope, documented operational consequences, authorized approval, and evaluation of less-privileged alternatives. It must never become a default deployment assumption.

### 2. Deployment-and-operations owns runtime profiles, persistence, exposure, and evidence

`deployment-and-operations` owns the operational implementation of the policy: supported runtime profiles, local-only port exposure, runtime-managed persistence, Docker CLI and Compose selection, Compose v1/v2 limitations, cgroup prerequisites, and evidence levels. This keeps security policy separate from deployment procedure.

### 3. Existing capability requirements are not duplicated

`local-messaging-environment` already owns RabbitMQ loopback exposure and broker resource boundaries. The new change adds a general local-only service exposure rule for all current and future local services and every published port. It does not restate RabbitMQ-specific topology, health, or broker evidence requirements.

`platform-security-governance` already owns execution-workload containment. The new requirement extends the same containment principle to platform service containers and local support services; it does not redefine execution provisioning, authorization, or workload resource policy.

### 4. Dependency direction: deployment consumes platform policy

`add-local-compose-deployment` consumes this change. The dependency direction is `establish-unprivileged-container-runtime-compatibility` → `add-local-compose-deployment`: the deployment depends on this policy change, the platform-wide policy is established first, and this change must not depend on deployment details.

The merge-order gate is manual. This policy change must be reviewed, approved, and integrated before the deployment change is implemented or integrated. The deployment change must not be archived or merged as complete while this policy remains unapproved or unintegrated. The installed OpenSpec version exposes no supported cross-change dependency metadata, so this rule is enforced through review and task sequencing rather than automatic OpenSpec enforcement.

The deployment must not redefine the platform-wide security policy or the RabbitMQ requirements owned by `local-messaging-environment`. Its planning artifacts must map the applicable requirements to deployment decisions and tasks.

### 5. Evidence is level-specific

Static architectural review, configuration validation, conventional-runtime verification, rootless runtime verification, and Docker Desktop verification are distinct evidence levels. A passing static test or `docker compose config` result is not runtime verification. An unavailable rootless daemon must produce an explicitly pending or unavailable result, never a success.

Acceptance criteria require evidence for each claimed level. The implementation tasks remain unchecked until the corresponding evidence is recorded.

This policy change verifies that profiles, prerequisites, evidence classification, and limitations are explicitly defined and reflected in downstream requirements. Actual deployment runtime evidence remains owned by `add-local-compose-deployment`; this change must not claim that deployment behavior has been tested.

### 6. Compose and resource-limit behavior must be explicit

The default Compose executable, any override, and the selected Docker daemon must be described consistently across Makefile targets and supporting scripts. Docker contexts and `DOCKER_HOST` are documented separately for Compose v1 and v2 because Compose v1 does not reliably follow CLI contexts.

Docker Compose v1 can ignore `deploy.resources.limits` outside Swarm mode. Documentation must not claim CPU or memory enforcement merely because the Compose file declares those limits. The supported enforcement path must be stated, and rootless cgroup v2/systemd user-delegation prerequisites must be distinguished from actual enforcement.

### 7. Static validation inspects every published port

A fixed list of expected mappings is insufficient. Static validation must enumerate all published host ports and reject bindings that are not loopback or that use privileged host ports. This protects future local services as well as current PostgreSQL, RabbitMQ, and Hermes services.

### 8. Existing implementation work is preserved and represented, not silently completed

The existing uncommitted implementation remains unchanged during this planning step. Tasks describe how to reconcile it with this change, including the loopback PostgreSQL binding, rootless documentation, context guidance, static tests, RabbitMQ and Hermes documentation adjustments, and the review corrections. No implementation task is marked complete.

## Ownership and Dependencies

| Concern | Normative owner | Relationship |
| --- | --- | --- |
| Host privilege independence | `platform-security-governance` | New platform-wide policy and scenarios |
| Host privilege exception governance | `platform-security-governance` | Authorized, scoped, documented exceptions with less-privileged alternatives |
| Unprivileged platform service containers | `platform-security-governance` | Extends existing containment without replacing execution-workload requirements |
| Supported runtime profiles | `deployment-and-operations` | Deployment compatibility and evidence |
| Local-only service exposure | `deployment-and-operations` | General rule; RabbitMQ-specific loopback remains under `local-messaging-environment` |
| Privilege-independent persistence | `deployment-and-operations` | Extends existing data lifecycle with rootless storage constraints |
| Docker CLI, Compose, context, cgroup, and resource-limit behavior | `deployment-and-operations` | Operational selection and limitations |
| Automatic host-security mutation prevention | `platform-security-governance` | New policy plus implementation audit |
| Compatibility evidence levels | `deployment-and-operations` | Verification and acceptance criteria |
| Full local deployment profile | `add-local-compose-deployment` | Consumes this change; dependency direction is establish → add-local |
| RabbitMQ topology, image/digest, volume, cookie, identity, health, exposure, and broker evidence | `local-messaging-environment` | Existing ownership; deployment consumes without duplication |

## Failure Behavior

- If the current user cannot reach a suitable daemon, commands fail with actionable guidance and do not request host root or modify host security settings.
- If a local-only service attempts a non-loopback or privileged host binding, static validation fails.
- If a runtime profile lacks recorded evidence, documentation and review treat that profile as unverified rather than supported.
- If a rootless host lacks cgroup v2 or systemd user delegation, resource-limit enforcement is reported as unavailable or limited rather than assumed.
- If Compose v1 ignores `deploy.resources.limits`, documentation and verification report that limitation instead of claiming enforcement.
- If an existing named volume contains data, compatibility changes preserve it; destructive volume operations are never part of validation.

## Risks / Trade-offs

- [Policy is too broad to enforce] → Keep requirements testable through explicit runtime profiles, port validation, compose configuration checks, and recorded evidence levels.
- [Security and deployment requirements overlap] → Assign policy to `platform-security-governance` and operational obligations to `deployment-and-operations`.
- [Rootless evidence remains unavailable] → Keep tasks unchecked and state the unverified status explicitly.
- [Compose v1 and v2 behavior diverges] → Document both paths and do not claim resource-limit enforcement without a supported mechanism.
- [Existing worktree changes drift from the new specification] → Reconcile the existing implementation through unchecked tasks before any implementation is considered complete.
- [Local deployment change diverges] → Require `add-local-compose-deployment` to consume and map these requirements; record the dependency in its planning artifacts without implementing deployment code here.
- [Manual merge-order gate is overlooked] → Require the gate to be stated in both changes and verified during review, because OpenSpec cannot enforce cross-change dependencies.
- [Exception becomes a default assumption] → Require authorized, scoped, documented approval and less-privileged alternatives before any exception is accepted.

## Migration Plan

1. Review and approve the new policy, specifications, and task ownership.
2. Reconcile the existing uncommitted implementation with the new requirements.
3. Add the static compatibility test to version control and strengthen it to inspect every published port.
4. Correct Compose v1, context, cgroup, resource-limit, automatic host-security mutation, stale documentation, and wording issues.
5. Validate policy-level conformance mapping and evidence classification.
6. Confirm downstream deployment requirements consume the policy without unsupported compatibility claims.
7. Leave actual deployment runtime evidence with the downstream deployment change; record unavailable profiles as pending.
8. Keep all implementation tasks unchecked until their required evidence is recorded.
