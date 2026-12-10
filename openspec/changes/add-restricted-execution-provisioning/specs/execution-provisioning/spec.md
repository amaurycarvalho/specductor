# Spec Delta

## Purpose

Defines the restricted provisioner contract and runtime containment for project-scoped execution environments.

## ADDED Requirements

### Requirement: Authenticated provisioner contract

The provisioner SHALL authenticate each execution contract and validate its project, execution, image, mounts, egress, resource limits, time limits, and cleanup policy before provisioning.

#### Scenario: Rejecting an invalid contract

- **WHEN** the provisioner receives an execution contract with an unapproved image or an expired identity
- **THEN** it rejects the contract and records the rejection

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

### Requirement: Deterministic cleanup

The provisioner SHALL clean up workspaces, worktrees, transient containers, caches, and non-retained logs on completion, failure, cancellation, or interruption.

#### Scenario: Cleaning up after failure

- **WHEN** an execution fails or is cancelled
- **THEN** the provisioner removes its temporary resources and records the cleanup result
