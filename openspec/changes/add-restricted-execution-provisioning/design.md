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

Cleanup also respects the post-commit boundary owned by the state transition. Credential revocation and physical resource cleanup for a de-association or removal are requested only after the owning PostgreSQL state transition commits; the provisioner never performs irreversible cleanup that precedes the commit. The provisioner treats the logical de-association or removal, which is already committed, as distinct from physical cleanup, which may still be pending, retried, or partially failed. Partial failures are reconciled rather than reported as complete success, and cleanup commands arrive through the Outbox-backed durable asynchronous handoff, so a crash or unavailable broker does not lose the obligation.

### 10. Asynchronous provisioning uses the platform messaging contract

The Control Plane and the restricted provisioner communicate asynchronously through the platform messaging contract owned by `add-control-plane-orchestration`. The command and event lifecycle covers at least:

| Phase | Platform messages |
| --- | --- |
| Workspace and environment startup | `workspace.provisioning.requested`, `workspace.provisioning.started`, `workspace.provisioning.completed`, `workspace.provisioning.failed` |
| Termination and cleanup | `workspace.cleanup.requested`, `workspace.cleanup.completed` |
| Execution environment outcome | provisioning success, failure, timeout, or resource failure reported as platform events |

A provisioning command references an authorized execution and carries only policy-approved constraints; the provisioner validates it against the authorized contract before acting. Provisioning commands are idempotent per operation identity so redelivery or duplicate publication does not create a second environment or workspace. The provisioner acknowledges a delivery only after the corresponding state is recorded so an interrupted acknowledgement does not repeat container creation.

Because external container operations cannot be atomic with a PostgreSQL transaction, the provisioner and Control Plane reconcile uncertain outcomes using the stable execution and operation identifiers rather than assuming a failed command had no effect.

### 11. Messaging does not weaken the provisioner boundary

RabbitMQ is transport, not authority. The provisioner remains the only component authorized to create and manage execution containers, and its asynchronous access is restricted to the queues it needs with least-privilege broker credentials. The messaging layer grants no additional provisioning authority, and the provisioner is not given broad broker administration or Control Plane access. Execution workloads receive neither broker credentials nor the ability to publish commands. Authorization is still evaluated by the Control Plane before a provisioning command is published, and the provisioner rejects commands that exceed the authorized contract.

## Interfaces and failure behavior

- **Provision(contract):** consumes an authorized provisioning command, validates identity, image allowlist and digest, mounts, egress, limits, and cleanup, and publishes a started, completed, or failed event; a rejected command publishes a rejection reason.
- **Terminate(command):** consumes a cleanup command, stops the workload, runs cleanup, and publishes a cleanup result; reconciliation covers interrupted cleanup.
- **Health/status:** exposes provisioner health and per-session state without secrets.
- Invalid, replayed, or duplicate contracts are rejected or processed idempotently. A provisioner crash leaves sessions recoverable through the Control Plane interruption flow; orphaned resources are reconciled by cleanup. Broker unavailability delays commands and events but does not change their authorization or make the broker authoritative.

## Risks / Trade-offs

- [Provisioner compromise is high impact] → Minimal authenticated contract, allowlists, and full audit.
- [Runtime containment differences] → Validate controls per supported deployment profile.
- [Egress rules become unmaintainable] → Start deny-by-default with a small allowlist and require policy review for additions.
- [Shared orchestration runtime weakens isolation] → Enforce workspace, credential, and network isolation; treat profiles as convenience, not a security boundary.
- [Credential exposure to agent content] → Scope credentials minimally, assume they are readable in the environment, and redact them from evidence.
- [Untrusted content requests privilege] → Keep authorization outside the environment; untrusted input cannot change capabilities or policy.
- [Cleanup races] → Make cleanup idempotent and reconcile orphans.
- [Messaging grants provisioning authority] → Keep authorization in the Control Plane and restrict provisioner broker access to the queues it needs.
- [Duplicate provisioning command] → Make provisioning commands idempotent per operation identity and record state before acknowledging.
- [Uncertain external container outcome] → Reconcile with stable execution and operation identifiers instead of assuming no effect.

## Migration Plan

1. Implement contract validation and rejection before any provisioning.
2. Implement the restricted container-provisioning authority with image allowlists.
3. Implement runtime controls and project-scoped workspaces.
4. Implement egress, resource, and time enforcement.
5. Implement credential scoping and untrusted-input handling.
6. Consume provisioning commands and publish provisioning and cleanup events through the platform messaging contract, with idempotent processing and restricted broker access.
7. Implement cleanup and orphan reconciliation, including interrupted-command recovery.
8. Validate with the containment test defined in `docs/misc/threat-model.md`.
