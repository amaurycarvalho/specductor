# Design

## Context

See `proposal.md` - Why. `add-local-compose-deployment` is intentionally standalone: it defines a generic pinned RabbitMQ service and does not consume the platform-wide unprivileged runtime policy or the canonical RabbitMQ contract. The two `establish-*` changes own those contracts, and `local-messaging-environment` remains the normative owner of RabbitMQ-specific behavior. This change closes the conformance gap without making the deployment change depend on it.

The prerequisite changes are planned and may be implemented in parallel, but this change is applied last.

## Goals / Non-Goals

**Goals:**

- Map and enforce the unprivileged runtime policy in the local deployment assets, documentation, and tests.
- Align the standalone broker service with the canonical RabbitMQ contract without duplicating or redefining it.
- Keep static/configuration, conventional, rootless, and Docker Desktop evidence separate.
- Preserve the independence of `add-local-compose-deployment` and the two `establish-*` changes.

**Non-Goals:**

- Redefine platform-wide host privilege, exception-governance, containment, runtime-profile, persistence, exposure, resource-limit, or evidence policy.
- Redefine RabbitMQ topology, health, cookie, process-identity, image/digest, or messaging-reliability requirements.
- Change the deployment topology, application architecture, images, or persistent-volume identities introduced by `add-local-compose-deployment`.
- Modify the planning artifacts of `add-local-compose-deployment`, the two `establish-*` changes, or any archived change.
- Claim runtime compatibility from static or configuration evidence.

## Decisions

### 1. Conformance is a downstream change, not a deployment prerequisite

The dependency direction is `establish-unprivileged-container-runtime-compatibility` → `apply-runtime-contracts-to-local-deployment`, `establish-canonical-rabbitmq-environment-contract` → `apply-runtime-contracts-to-local-deployment`, and `add-local-compose-deployment` → `apply-runtime-contracts-to-local-deployment`. The reverse edges do not exist.

The merge-order gate is manual because OpenSpec exposes no supported cross-change dependency metadata. All three prerequisites must be reviewed, approved, and integrated before this change is implemented or integrated. `add-local-compose-deployment` remains independently applicable before this change and before the two `establish-*` changes.

### 2. Policy ownership stays upstream

`platform-security-governance` owns host privilege independence, the no-automatic-host-security-change rule, exception governance, platform service containment, and official-image privilege handling. `deployment-and-operations` owns runtime profiles, local-only exposure, persistence, runtime selection, resource limits, and evidence levels. The local deployment implementation references those requirements and adds no competing rule.

### 3. The canonical RabbitMQ contract is consumed, not replaced

`local-messaging-environment` owns the RabbitMQ contract established by `establish-canonical-rabbitmq-environment-contract`. This change replaces the generic broker values with the canonical image reference and digest, volume, cookie and process identity, initialization and health behavior, operational commands, network connectivity, loopback host access, and integration-test reliability. No second digest is introduced.

### 4. Evidence is recorded per profile

Static/configuration validation is not runtime evidence. Conventional Docker Engine, Docker Rootless, and Docker Desktop evidence are recorded separately. An unavailable environment stays pending; a failed runtime test is recorded as a failure, not as unavailability. This change may complete its planning tasks while leaving runtime evidence tasks unchecked when the environment is unavailable.

### 5. The standalone deployment remains a valid intermediate state

After `add-local-compose-deployment` and before this change, the deployment is a runnable local profile with a generic pinned broker. This change tightens conformance without requiring the deployment change to wait for it. Rollback of this change returns the deployment to that standalone state while preserving persistent data.

## Ownership and Dependencies

| Concern | Normative owner | Relationship |
| --- | --- | --- |
| Host privilege independence, exception governance, host-security mutation prohibition, containment, official-image privilege handling | `platform-security-governance` | Consumed without redefinition |
| Runtime profiles, local-only exposure, persistence, runtime selection, resource limits, evidence levels | `deployment-and-operations` | Consumed without redefinition |
| RabbitMQ image/digest, volume, cookie, process identity, initialization, health, loopback access, integration-test reliability | `local-messaging-environment` | Consumed without redefinition |
| Local deployment topology and assets | `add-local-compose-deployment` | Prerequisite; this change aligns its assets to the contracts |
| Contract conformance and deployment runtime evidence | `apply-runtime-contracts-to-local-deployment` | This change |

## Failure Behavior

- If a prerequisite change is not integrated, this change stops at the conformance baseline instead of implementing against an unapproved contract.
- If an exception is required, it follows the platform-wide governance rule and is not treated as a default.
- If the canonical image digest is unavailable or differs from the reference, the alignment fails closed instead of introducing a second digest.
- If a local-only service binds a non-loopback or privileged host port, static validation fails.
- If a runtime profile is unavailable, its evidence stays pending; static validation is never substituted for runtime evidence.

## Risks / Trade-offs

- [Deployment drifts from the contracts] → Map every applicable requirement to a deployment decision and task, and add static validation for host-security, containment, and port rules.
- [Broker alignment duplicates the canonical contract] → Reference the canonical image/digest and RabbitMQ requirements instead of copying them.
- [Manual merge-order gate is overlooked] → State the gate in this change and verify it during review; do not mark implementation complete while a prerequisite is unintegrated.
- [Runtime evidence is unavailable] → Keep the tasks unchecked, record the limitation, and avoid compatibility claims.
- [Add-local is re-coupled to the contracts] → Do not modify the add-local planning artifacts; this change only adds downstream requirements and tasks.

## Migration Plan

1. Confirm the three prerequisite changes are reviewed, approved, and integrated.
2. Map each applicable platform and RabbitMQ requirement to the deployment assets and tasks.
3. Align Compose assets, Makefile targets, scripts, setup documentation, compatibility metadata, and tests to the unprivileged runtime policy.
4. Replace the generic broker values with the canonical RabbitMQ contract.
5. Run static and configuration validation, including every-port and host-security checks.
6. Record conventional, rootless, and Docker Desktop runtime evidence separately, leaving unavailable profiles pending.
7. Roll back by reverting this change's asset alignment while preserving named volumes and the standalone deployment.
