# platform-security-governance Specification

## Purpose

Defines mandatory trust boundaries, authorization, workload containment, audit, and recovery behavior for SpecDuctor executions.

## Requirements

### Requirement: Least-privilege execution authorization

The platform SHALL authorize control-plane actions, project executions, agent capabilities, runner access, GitHub tokens, and credential use according to least privilege and project scope.

#### Scenario: Authorizing an execution

- **WHEN** an actor or service requests a project execution
- **THEN** the platform permits only the project-scoped capabilities and credentials authorized for that execution

### Requirement: Contained execution environments

The platform SHALL execute project workloads as non-root, without privileged containers, unrestricted Linux capabilities, or unrestricted Docker socket access. It SHALL enforce an explicit filesystem-mount policy, network-egress policy, resource limits, and execution-time limits.

#### Scenario: Provisioning a workload

- **WHEN** the platform provisions an execution environment
- **THEN** the environment receives only policy-approved mounts, capabilities, network access, resources, and runtime duration

### Requirement: Credential separation and exposure awareness

The platform SHALL separate platform credentials from project execution credentials and SHALL inject a credential only into the authorized execution environment that requires it. The platform SHALL treat an injected credential as accessible to the agent and code in that environment and SHALL constrain its scope accordingly.

#### Scenario: Supplying a repository credential

- **WHEN** an execution requires an authorized repository credential
- **THEN** the platform injects the project-scoped credential only into that environment, records a non-secret reference, and does not expose the value in logs or artifacts

### Requirement: Untrusted execution input

The platform SHALL treat repository content, generated artifacts, external instructions, and agent-provided output as untrusted input until evaluated under the project's authorization and policy controls.

#### Scenario: Processing repository instructions

- **WHEN** an execution reads instructions from a project repository
- **THEN** the platform does not expand the execution's authorized capabilities solely because those instructions request it

### Requirement: Project boundary protection

The platform SHALL prevent an execution from accessing another project's workspace, credential reference, network resource, log, artifact, or audit record unless an explicit policy-authorized relationship permits that access.

#### Scenario: Cross-project access attempt

- **WHEN** an execution attempts to access a resource owned by a different project
- **THEN** the platform denies the access and records the relevant security evidence

### Requirement: Human approval gates and auditability

The platform SHALL record authorization decisions, lifecycle transitions, approval-gate outcomes, execution identity, and relevant evidence references in project-scoped audit records.

#### Scenario: Requiring human approval

- **WHEN** a project policy requires approval before a governed transition
- **THEN** the platform blocks the transition until an authorized human decision is recorded in the audit trail

### Requirement: Interrupted execution recovery

The platform SHALL preserve sufficient project-scoped execution state, logs, and artifact references to identify interrupted executions and support authorized recovery, cleanup, or retry decisions.

#### Scenario: Execution interruption

- **WHEN** an execution stops before its terminal lifecycle state
- **THEN** the platform records the interruption and exposes a recoverable state for authorized review
