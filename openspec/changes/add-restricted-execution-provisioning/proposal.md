# Proposal

## Why

The foundation requires contained, project-scoped execution but does not define the provisioner boundary that enforces it. This change turns the threat model into an implementable restricted provisioner so that untrusted repository content and agent output cannot escalate to the host or reach another project.

## What Changes

- Introduce the `execution-provisioning` capability.
- Define an authenticated restricted provisioner contract that validates project, execution, image, mounts, egress, resources, time, and cleanup.
- Enforce non-root execution, no privileged containers, no unrestricted capabilities, and no Docker socket in workloads.
- Define project-scoped workspaces.
- Define cleanup for workspaces, worktrees, transient containers, caches, and non-retained logs.

## Capabilities

### New Capabilities

- `execution-provisioning`: Defines the restricted provisioner contract, runtime controls, mount and egress policy, resource/time limits, project-scoped workspaces, and cleanup.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for the privileged provisioning boundary. It depends on `add-control-plane-orchestration` for the execution contract and targets the controls in `docs/misc/threat-model.md` and `docs/rfcs/0001-restricted-execution-provisioning.md`.
