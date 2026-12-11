# Spec Delta

## Purpose

Defines the restricted provisioner contract, execution isolation, runtime containment, credential handling, and untrusted-input treatment for project-scoped execution environments.

## ADDED Requirements

### Requirement: Authenticated provisioner contract

The provisioner SHALL authenticate each execution contract and validate its project, execution, image, mounts, egress, resource limits, time limits, and cleanup policy before provisioning.

#### Scenario: Rejecting an invalid contract

- **WHEN** the provisioner receives an execution contract with an unapproved image or an expired identity
- **THEN** it rejects the contract and records the rejection

### Requirement: Asynchronous provisioning command and event lifecycle

The Control Plane and the provisioner SHALL communicate provisioning operations through the platform messaging contract owned by the `messaging-infrastructure` capability, covering workspace and environment startup, provisioning success or failure, termination, and resource cleanup.

#### Scenario: Provisioning a workspace asynchronously

- **WHEN** the Control Plane authorizes a provisioning operation
- **THEN** it publishes a provisioning command that the provisioner consumes, and the provisioner publishes started, completed, or failed events through the messaging layer

#### Scenario: Requesting termination and cleanup

- **WHEN** an execution completes, fails, is cancelled, or is interrupted
- **THEN** a cleanup command is published and the provisioner publishes a cleanup result without requiring synchronous coupling

### Requirement: Idempotent provisioning commands

The provisioner SHALL process provisioning commands idempotently per operation identity, SHALL not create a duplicate environment or workspace on redelivery, and SHALL reconcile uncertain container outcomes using stable execution and operation identifiers.

#### Scenario: Duplicate provisioning command

- **WHEN** the provisioner receives the same provisioning command more than once
- **THEN** it does not create a second environment or workspace and converges to the same outcome

#### Scenario: Uncertain container outcome

- **WHEN** a container operation fails or its result is unknown
- **THEN** the provisioner reconciles the outcome instead of assuming the operation had no effect

### Requirement: Provisioner messaging isolation

The provisioner's asynchronous access SHALL be limited to the queues and least-privilege broker credentials it requires, and messaging SHALL NOT grant the provisioner broader provisioning or Control Plane authority or expose broker credentials to execution workloads.

#### Scenario: Messaging cannot expand provisioning authority

- **WHEN** a provisioning command requests an operation outside the authorized contract
- **THEN** the provisioner rejects it even if the command arrived through the broker

#### Scenario: Workloads have no broker access

- **WHEN** an execution workload runs
- **THEN** it receives no broker credentials and cannot publish provisioning or control messages

### Requirement: Provisioner is the only container-management authority

The provisioner SHALL be the only platform component authorized to create and manage execution containers, and the orchestration runtime SHALL NOT receive unrestricted Docker daemon access or `/var/run/docker.sock`.

#### Scenario: Requesting Docker socket access

- **WHEN** the orchestration runtime or a workload requests Docker socket access
- **THEN** the provisioner denies the request and records it

### Requirement: Orchestration runtime and execution environment are separate trust boundaries

The platform SHALL manage a separately isolated orchestration runtime and isolated execution workspaces, and SHALL NOT treat the orchestration runtime and the coding execution environment as the same security boundary.

#### Scenario: Orchestrating multiple projects

- **WHEN** one orchestration runtime serves more than one project
- **THEN** each project's workspaces, credentials, networks, and evidence remain isolated from the others

#### Scenario: Profiles are not a security boundary

- **WHEN** isolation between trust domains is required
- **THEN** the platform uses separate runtimes or stronger isolation rather than relying on orchestration profiles or session separation alone

### Requirement: Image allowlist

The provisioner SHALL provision only images on the explicit project or deployment allowlist, using an immutable image digest where available.

#### Scenario: Requesting an unapproved image

- **WHEN** a contract requests an image that is not on the allowlist
- **THEN** the provisioner rejects the contract and records the rejection

### Requirement: Non-root isolated runtime

The provisioner SHALL execute workloads as a non-root user without privileged containers, unrestricted Linux capabilities, or access to the Docker socket.

#### Scenario: Requesting privileged execution

- **WHEN** a workload requests a privileged container, added capabilities, or Docker socket access
- **THEN** the provisioner denies the request

### Requirement: Mount policy

The provisioner SHALL mount only project-scoped workspaces and policy-approved inputs and SHALL deny host paths, devices, and other projects' paths.

#### Scenario: Requesting a host mount

- **WHEN** a contract requests a host path or another project's workspace
- **THEN** the provisioner rejects the mount

### Requirement: Network egress policy

The provisioner SHALL deny network egress by default and permit only policy-approved destinations, blocking project-crossing and metadata endpoints.

#### Scenario: Reaching an unapproved destination

- **WHEN** a workload attempts to reach an unapproved network destination
- **THEN** the provisioner blocks the connection and records the attempt

### Requirement: Resource and time limits

The provisioner SHALL enforce CPU, memory, process, and execution-time limits and SHALL terminate a workload that exceeds them.

#### Scenario: Exceeding an execution-time limit

- **WHEN** a workload exceeds its execution-time limit
- **THEN** the provisioner terminates it and reports a timeout outcome

### Requirement: Project-scoped workspaces

The provisioner SHALL allocate a workspace bound to exactly one project and execution session and SHALL prevent access to another project's workspace.

#### Scenario: Accessing another workspace

- **WHEN** a workload attempts to access another project's workspace
- **THEN** the provisioner denies the access and records it

### Requirement: Credential scoping and exposure awareness

The provisioner SHALL inject only project- and execution-scoped credentials into the authorized environment, SHALL record non-secret references, SHALL redact credential values from logs and evidence, and SHALL assume an injected credential is accessible to the agent and code in that environment.

#### Scenario: Injecting a credential

- **WHEN** an execution requires a credential
- **THEN** the provisioner injects only the scoped credential into that environment, records a non-secret reference, and redacts the value from output

#### Scenario: Limiting credential scope

- **WHEN** a credential would grant access beyond the current project or execution
- **THEN** the provisioner rejects or narrows it according to least privilege

### Requirement: Untrusted execution input

The platform SHALL treat repository contents, specifications, GitHub issues, pull requests, comments, external documents, and agent-generated content as untrusted input, and SHALL NOT expand authorization because untrusted content requests it.

#### Scenario: Prompt injection in repository content

- **WHEN** untrusted repository content instructs the agent to grant itself additional capabilities or credentials
- **THEN** the platform does not expand authorization and the attempt is recorded

#### Scenario: Authenticated but untrusted content

- **WHEN** content arrives from an authenticated webhook or external sender
- **THEN** the platform still treats the content as untrusted input for authorization purposes

### Requirement: Deterministic cleanup

The provisioner SHALL clean up workspaces, worktrees, transient containers, caches, and non-retained logs on completion, failure, cancellation, or interruption.

#### Scenario: Cleaning up after failure

- **WHEN** an execution fails or is cancelled
- **THEN** the provisioner removes its temporary resources and records the cleanup result

### Requirement: Post-commit cleanup and revocation

The provisioner SHALL perform credential revocation and physical resource cleanup for a de-association or removal only after the owning PostgreSQL state transition has committed, SHALL keep logical de-association or removal distinct from physical cleanup, and SHALL reconcile partial cleanup or revocation failures.

#### Scenario: Cleanup after commit

- **WHEN** a de-association or removal state transition commits and a cleanup command is delivered
- **THEN** the provisioner performs the physical cleanup and revocation only after that commit

#### Scenario: No cleanup before commit

- **WHEN** the owning state transition has not committed
- **THEN** the provisioner performs no irreversible cleanup or credential revocation

#### Scenario: Logical versus physical state

- **WHEN** the logical de-association or removal has committed but physical cleanup is pending or fails
- **THEN** the provisioner keeps the logical transition valid and records the physical cleanup as pending or failed for reconciliation

#### Scenario: Partial cleanup reconciliation

- **WHEN** a cleanup or revocation step fails partway through
- **THEN** the provisioner records the partial failure and reconciles the remaining work instead of reporting complete success
