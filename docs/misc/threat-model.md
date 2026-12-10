# Restricted Execution Threat Model

- Status: Active
- Scope: Restricted provisioner contract, runtime controls, mount policy, network egress policy, and resource/time limits
- Related: `docs/rfcs/0001-restricted-execution-provisioning.md`, `openspec/specs/platform-security-governance/spec.md`, `openspec/specs/project-isolation/spec.md`

## Purpose

This threat model analyzes the privileged boundary that provisions project execution and the untrusted inputs it processes. It identifies threats to host integrity, project isolation, and governance, and states the controls that must be validated before implementation. It focuses on three required threats: host escalation, untrusted repository instructions, and cross-project access.

## Trust boundaries and assets

| Boundary | Trusted side | Untrusted side |
| --- | --- | --- |
| Control Plane to provisioner | Authorized execution contract issued by the Control Plane | A forged, replayed, or over-broad contract request |
| Provisioner to host | Provisioner policy engine | Repository content, agent output, and runtime requests |
| Execution environment to project data | Project-scoped workspace and references | Other projects' workspaces, credentials, logs, artifacts, and audit records |
| Execution environment to network | Deny-by-default egress with an allowlist | Arbitrary external endpoints and metadata services |
| Execution environment to Docker daemon | Provisioner only, via a narrow contract | Direct Docker socket access from orchestrators or workloads |

Assets: host integrity; persistent platform state; project credentials; project workspaces and artifacts; audit records; other projects' data; release integrity.

## Threat actors and inputs

- A malicious or compromised repository that supplies instructions, scripts, build files, or agent prompts.
- A compromised or misconfigured coding agent or orchestrator that requests broader access.
- A mistaken authorized user who requests an unsafe execution.
- An attacker reaching the network from inside a running execution.

Repository content, generated artifacts, external instructions, and agent output are untrusted input even when the project is trusted.

## Threat analysis

### T1. Host escalation

| Vector | Control |
| --- | --- |
| Privileged container or unrestricted capabilities | Reject `privileged`, disallow added capabilities, drop by default, and run non-root with a fixed non-root user |
| Docker socket or host device access | Never mount the Docker socket into workloads; the provisioner alone holds provisioning authority through its contract |
| Unrestricted host mounts | Mount only project-scoped workspaces and approved read-only inputs; deny host paths, home directories, and other projects' paths |
| Kernel or runtime breakout | Use a supported runtime with current patches; document runtime-specific containment and validate per deployment profile |
| Resource exhaustion of the host | Enforce CPU, memory, process, and execution-time limits and terminate on breach |

### T2. Untrusted repository instructions

| Vector | Control |
| --- | --- |
| Repository content requests more capabilities | The provisioner enforces the authorized contract; instructions cannot expand capabilities, mounts, egress, or limits |
| Prompt injection in code, comments, or generated text | Treat as untrusted input; capability decisions are made from the authorized contract, not from content |
| Malicious build or test scripts | Run inside the contained environment with the same mount, egress, capability, and time limits |
| Exfiltration through logs or artifacts | Redact secrets and record references, not values; scan or withhold untrusted artifacts from other projects |

### T3. Cross-project access

| Vector | Control |
| --- | --- |
| Reusing a workspace, credential, or cache across projects | Bind every session, workspace, branch, worktree, credential reference, log, artifact, and audit record to exactly one project |
| Reading another project's paths or volumes | Mount only the requesting project's workspace and approved inputs; deny by default |
| Reaching another project over the network | Project-scoped networks or namespace isolation; deny cross-project traffic unless an explicit policy authorizes it |
| Leaking references through shared metadata or logs | Project-scoped audit and observability; non-secret references only |

### T4. Contract and provisioning abuse

| Vector | Control |
| --- | --- |
| Forged or replayed contract | Authenticate the Control Plane to the provisioner; bind a contract to execution identity and expiry; reject reuse |
| Over-broad image or digest | Allowlist images and digests; reject unpinned or unapproved images |
| Unsafe egress | Deny by default; allow only policy-approved destinations, including blocking cloud metadata endpoints |
| Orphaned or uncollected workloads | Record every request and outcome; enforce cleanup of workspaces, worktrees, transient containers, caches, and non-retained logs |

### T5. Credential exposure

| Vector | Control |
| --- | --- |
| Secret values in images, bundles, or configuration | Secrets are external and injected as scoped references; never stored in repository-managed configuration |
| Credential visible to agent and code | Accept that an injected credential is readable by the environment; constrain scope, lifetime, and project binding; clean up after execution |
| Secrets in logs or evidence | Redact values; record non-secret references only |

## Required controls summary

- Non-root execution, no privileged containers, no unrestricted capabilities, and no Docker socket in workloads.
- Provisioner is the only holder of container-provisioning authority and validates project, execution, image, mounts, egress, resources, time, and cleanup.
- Deny-by-default mount and egress policies, project-scoped by construction.
- Authentication and expiry on the execution contract; allowlisted images and digests.
- Resource and time limits with termination on breach.
- Project-scoped audit evidence for every request and outcome.
- Secret values never in repository-managed configuration; redaction in logs and artifacts.

## Residual risks

- The provisioner remains privileged; a compromise is high impact. Mitigate with a minimal authenticated contract, allowlists, and per-request audit.
- Containment differs by container runtime and host kernel; validate each supported deployment profile.
- An injected credential is readable by the receiving agent and code; mitigate with minimal scope, short lifetime, and cleanup.
- A zero-day runtime escape is possible; this model reduces but does not eliminate host-level risk.

## Validation

Before implementation is accepted, a containment test must demonstrate that:

1. a workload cannot reach the host, Docker socket, or host devices (host escalation denied);
2. repository instructions cannot expand capabilities, mounts, egress, or limits (untrusted instructions contained);
3. a workload cannot read or reach another project's workspace, credential, network, log, artifact, or audit record (cross-project access denied).

## References

- `docs/rfcs/0001-restricted-execution-provisioning.md`
- `openspec/specs/platform-security-governance/spec.md`
- `openspec/specs/project-isolation/spec.md`
- `docs/misc/data-retention-and-recovery.md`
- `docs/misc/github-integration-permissions.md`
