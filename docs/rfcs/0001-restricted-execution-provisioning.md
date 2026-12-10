# RFC-0001: Restricted Execution Provisioning and Runtime Containment

- Status: Proposed
- Date: 2026-12-10
- Source: `openspec/changes/archive/2026-12-10-establish-specductor-foundation/design.md` (Decisions 4 and 5; Open Questions)
- Related: `docs/adrs/0001-control-plane-execution-plane.md`

## Problem

Execution workloads run repository content, external instructions, and agent output that must be treated as untrusted. If execution can reach the host, the Docker socket, another project's data, or the network without limits, a single malicious or mistaken run can escalate privileges or leak cross-project state. The platform needs a provisioner boundary that is powerful enough to run real work but narrow enough to contain it.

## Root Cause

The foundation requires isolation but does not yet specify the provisioner contract, runtime controls, mount policy, egress policy, or resource/time limits. Without a minimal, validated contract, the provisioner either becomes an all-powerful privileged service or blocks legitimate execution. The root cause is the absence of a threat-modeled, authenticated capability boundary that is the only holder of container-provisioning authority.

## Options

1. **Direct Docker socket access for orchestrators**
   - Simple to integrate, but grants host-equivalent control and enables cross-project escalation. Rejected by the foundation.
2. **Single all-powerful agent service**
   - Collapses governance, persistence, and privileged execution into one trust boundary. Rejected by the foundation.
3. **Restricted provisioner with a validated execution contract**
   - One privileged boundary that validates project, execution, image, mounts, egress, resource/time limits, and cleanup policy before provisioning.
4. **Kubernetes-based isolation**
   - Strong scheduling and isolation primitives, but rejected as unnecessary at the current stage and too costly for local-first deployment.

## Better Solution

Adopt option 3: a **restricted provisioner** that is the only component allowed to receive narrowly scoped container-provisioning authority. It authenticates each authorized execution contract and validates:

- project and execution identity, image allowlist, and digest;
- mount policy (no unrestricted host mounts, project-scoped workspaces only);
- network egress policy (deny by default, explicit allowlist);
- non-root execution, no privileged containers, no unrestricted Linux capabilities;
- CPU, memory, and execution-time limits;
- cleanup policy for workspaces, worktrees, transient containers, caches, and non-retained logs;
- audit evidence for every request and outcome.

The Control Plane issues the contract; the provisioner enforces it; the runner reports status and evidence back to the Control Plane.

## Evaluations

- **Security**: Removes host-equivalent control from orchestrators and confines privileged authority to one audited boundary.
- **Isolation**: Deny-by-default mounts and egress plus project-scoped workspaces prevent cross-project leakage.
- **Operability**: Contained in the local Docker Compose profile while preserving the same contract for remote profiles.
- **Cost/Complexity**: Higher than direct socket access but lower than Kubernetes; matches the foundation's local-first scope.
- **Residual risks**: The provisioner is still privileged; containment differs by runtime. Mitigate with allowlists, authentication, audit, and per-profile validation.
- **Acceptance**: A threat-model and a containment test demonstrate that host escalation, untrusted repository instructions, and cross-project access are denied.
