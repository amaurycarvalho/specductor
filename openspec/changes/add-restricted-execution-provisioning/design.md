# Design

## Context

The foundation and `docs/rfcs/0001-restricted-execution-provisioning.md` select a single restricted provisioner as the only holder of container-provisioning authority. `docs/misc/threat-model.md` enumerates the threats this boundary must contain. This change implements that boundary for the local Docker Compose profile while preserving portable policy outcomes for remote profiles.

## Goals / Non-Goals

**Goals:**

- Authenticate and validate every execution contract.
- Enforce non-root, unprivileged containment with no Docker socket.
- Enforce mount, egress, resource, and time policies.
- Provide project-scoped workspaces and deterministic cleanup.

**Non-Goals:**

- Define the execution lifecycle or orchestration transport.
- Implement release distribution or deployment orchestration.
- Choose a security product or kernel hardening module.

## Decisions

### 1. The provisioner is the only privileged component

Orchestrators and workloads never receive Docker socket access. The provisioner receives authenticated contracts and performs provisioning on their behalf. Direct socket mounting was rejected in the foundation because it grants host-equivalent control.

### 2. Policy outcomes are portable; enforcement is profile-specific

The contract expresses outcomes: allowed images, mounts, egress destinations, capabilities, and limits. The Docker Compose profile enforces them with its runtime primitives; remote profiles enforce the same outcomes with their own primitives. This keeps behavior consistent without binding to one runtime.

### 3. Deny by default

Mounts and egress are denied unless explicitly allowlisted. Workspaces are project-scoped and freshly allocated per session. Metadata endpoints and other projects' networks are always denied.

### 4. Time and resources are hard limits

CPU, memory, process count, and wall-clock time are enforced, and a breach terminates the workload. The outcome is reported to the Control Plane as a timeout or resource failure, not as success.

### 5. Cleanup is deterministic and audited

Every session has a cleanup policy executed on completion, failure, cancellation, or interruption. Cleanup is idempotent, and incomplete cleanup is a recorded recoverable incident. Temporary data is disposable per `docs/misc/data-retention-and-recovery.md`.

## Interfaces and failure behavior

- **Provision(contract):** validates identity, image digest, mounts, egress, limits, and cleanup; returns a running session or a rejection reason.
- **Terminate(status):** stops the workload and runs cleanup; returns evidence references.
- **Health/status:** exposes provisioner health and per-session state without secrets.
- Invalid or replayed contracts are rejected. A provisioner crash leaves sessions recoverable through the Control Plane interruption flow; orphaned resources are reconciled by cleanup.

## Risks / Trade-offs

- [Provisioner compromise is high impact] → Minimal authenticated contract, allowlists, and full audit.
- [Runtime containment differences] → Validate controls per supported deployment profile.
- [Egress rules become unmaintainable] → Start deny-by-default with a small allowlist and require policy review for additions.
- [Cleanup races] → Make cleanup idempotent and reconcile orphans.

## Migration Plan

1. Implement contract validation and rejection before any provisioning.
2. Implement runtime controls and project-scoped workspaces.
3. Implement egress, resource, and time enforcement.
4. Implement cleanup and orphan reconciliation.
5. Validate with the containment test defined in `docs/misc/threat-model.md`.
