# Proposal

## Why

The foundation requires contained, project-scoped execution but does not define the provisioner boundary that enforces it. This change turns the threat model into an implementable restricted provisioner so that untrusted repository content and agent output cannot escalate to the host, reach another project, or obtain unauthorized credentials.

## What Changes

- Introduce the `execution-provisioning` capability.
- Define an authenticated restricted provisioner contract that validates project, execution, image, mounts, egress, resources, time, and cleanup.
- Make the provisioner the only component authorized to create and manage execution containers, with no Docker socket access for the orchestration runtime or workloads.
- Define orchestration runtime and execution environment as separate trust boundaries, including multi-project orchestration under enforced isolation.
- Enforce non-root execution, no privileged containers, no unrestricted capabilities, and image allowlists.
- Define project-scoped workspaces and explicit credential scoping, exposure awareness, and redaction.
- Define the asynchronous provisioning command and event lifecycle between the Control Plane and the restricted provisioner through the platform messaging contract, while keeping the provisioner the only container-management authority.
- Restrict provisioner broker access to least privilege and prevent messaging from granting provisioning authority or exposing broker credentials to execution workloads.
- Treat repository content, specifications, GitHub content, external documents, and agent output as untrusted input resistant to prompt injection.
- Define cleanup for workspaces, worktrees, transient containers, caches, and non-retained logs.

## Capabilities

### New Capabilities

- `execution-provisioning`: Defines the restricted provisioner contract, execution isolation, runtime controls, image/mount/egress policy, resource/time limits, credential handling, untrusted input, project-scoped workspaces, and cleanup.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for the privileged provisioning boundary. It depends on `add-control-plane-orchestration` for the execution contract and the platform messaging contract and is the primary owner of execution isolation and credential exposure. It resolves the pinned execution-environment profile through `add-configuration-profile-registry` and records provisioning decisions through `add-audit-trail` with actor attribution. It targets `docs/misc/threat-model.md` and `docs/rfcs/0001-restricted-execution-provisioning.md`, and its deployment implications are carried by `add-local-compose-deployment`.
