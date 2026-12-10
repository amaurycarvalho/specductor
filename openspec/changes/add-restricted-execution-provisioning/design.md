# Design

## Context

The foundation and `docs/rfcs/0001-restricted-execution-provisioning.md` select a single restricted provisioner as the only holder of container-provisioning authority. `docs/misc/threat-model.md` enumerates the threats this boundary must contain. This change implements that boundary for the local Docker Compose profile while preserving portable policy outcomes for remote profiles.

This change is the primary owner of execution isolation, the restricted provisioning boundary, credential exposure, and untrusted-input containment. It treats the orchestration runtime as a separate concern from the execution environment.

## Goals / Non-Goals

**Goals:**

- Authenticate and validate every execution contract.
- Enforce non-root, unprivileged containment with no Docker socket.
- Enforce image, mount, egress, resource, and time policies.
- Provide project-scoped workspaces and deterministic cleanup.
- Define credentials and untrusted input handling for execution environments.

**Non-Goals:**

- Define the execution lifecycle or orchestration integration contract, which belong to `add-control-plane-orchestration`.
- Implement release distribution or deployment orchestration.
- Choose a security product or kernel hardening module.

## Decisions

### 1. The provisioner is the only privileged component

Orchestrators, coding agents, and workloads never receive Docker daemon access or `/var/run/docker.sock`. The provisioner receives authenticated contracts and is the only platform component authorized to create and manage execution containers. It performs provisioning on their behalf. Direct socket mounting was rejected in the foundation because it grants host-equivalent control.

### 2. Orchestration runtime and execution environment are different trust boundaries

Hermes and the coding execution environment are not the same security boundary. The architecture supports a separately managed orchestration runtime, isolated execution workspaces, repository-specific working directories, restricted execution containers, project-specific configuration and credentials, and explicit resource and time limits.

A single Hermes runtime may orchestrate multiple projects and sessions when isolation requirements are satisfied. One Hermes container per project is not a default architectural assumption. However, Hermes profiles or session separation are not treated as security boundaries by themselves; separate Hermes runtimes or stronger isolation mechanisms may be introduced when distinct trust domains require them.

### 3. Policy outcomes are portable; enforcement is profile-specific

The contract expresses outcomes: allowed images, mounts, egress destinations, capabilities, and limits. The Docker Compose profile enforces them with its runtime primitives; remote profiles enforce the same outcomes with their own primitives. This keeps behavior consistent without binding to one runtime.

### 4. Deny by default

Images, mounts, and egress are denied unless explicitly allowlisted. Workspaces are project-scoped and freshly allocated per session. Metadata endpoints and other projects' networks are always denied.

### 5. Time and resources are hard limits

CPU, memory, process count, and wall-clock time are enforced, and a breach terminates the workload. The outcome is reported to the Control Plane as a timeout or resource failure, not as success.

### 6. Provisioning controls are explicit and auditable

The provisioning architecture enforces explicit image allowlists (by digest where possible), restricted filesystem mounts, non-root execution where possible, restricted Linux capabilities, no privileged containers, CPU and memory limits, execution time limits, network and egress restrictions, project and execution isolation, controlled workspace lifecycle, and controlled cleanup and resource reclamation. Every provisioning decision and rejection is recorded.

### 7. Credentials are scoped and exposure is assumed

Credentials are scoped to the project and execution that require them and are provisioned through the external secret source as non-secret references. The design does not assume that injecting a credential into an environment variable makes it inaccessible to the agent or code running in that execution environment. The risk is documented and least-privilege access is enforced; credentials are redacted from logs and artifacts.

### 8. All external content is untrusted input

Repository contents, specifications, GitHub issues, pull requests, comments, external documents, and agent-generated content are untrusted input. The architecture accounts for prompt injection and attempts to influence tool permissions, credentials, or execution policies through untrusted content. Authenticating a webhook or external sender does not make the content itself trustworthy, and no untrusted content can expand the execution's authorized capabilities.

### 9. Cleanup is deterministic and audited

Every session has a cleanup policy executed on completion, failure, cancellation, or interruption. Cleanup is idempotent, and incomplete cleanup is a recorded recoverable incident. Temporary data is disposable per `docs/misc/data-retention-and-recovery.md`.

## Interfaces and failure behavior

- **Provision(contract):** validates identity, image allowlist and digest, mounts, egress, limits, and cleanup; returns a running session or a rejection reason.
- **Terminate(status):** stops the workload and runs cleanup; returns evidence references.
- **Health/status:** exposes provisioner health and per-session state without secrets.
- Invalid or replayed contracts are rejected. A provisioner crash leaves sessions recoverable through the Control Plane interruption flow; orphaned resources are reconciled by cleanup.

## Risks / Trade-offs

- [Provisioner compromise is high impact] → Minimal authenticated contract, allowlists, and full audit.
- [Runtime containment differences] → Validate controls per supported deployment profile.
- [Egress rules become unmaintainable] → Start deny-by-default with a small allowlist and require policy review for additions.
- [Shared orchestration runtime weakens isolation] → Enforce workspace, credential, and network isolation; treat profiles as convenience, not a security boundary.
- [Credential exposure to agent content] → Scope credentials minimally, assume they are readable in the environment, and redact them from evidence.
- [Untrusted content requests privilege] → Keep authorization outside the environment; untrusted input cannot change capabilities or policy.
- [Cleanup races] → Make cleanup idempotent and reconcile orphans.

## Migration Plan

1. Implement contract validation and rejection before any provisioning.
2. Implement the restricted container-provisioning authority with image allowlists.
3. Implement runtime controls and project-scoped workspaces.
4. Implement egress, resource, and time enforcement.
5. Implement credential scoping and untrusted-input handling.
6. Implement cleanup and orphan reconciliation.
7. Validate with the containment test defined in `docs/misc/threat-model.md`.
