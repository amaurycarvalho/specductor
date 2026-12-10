# Spec Delta

## Purpose

Defines the Control Plane governed execution contract, lifecycle states, authorization, cancellation, status, evidence, and recovery semantics.

## ADDED Requirements

### Requirement: Execution identity and binding

The Control Plane SHALL assign each delegated execution an identity bound to exactly one project and repository, with references to the authorized request, workspace, and specification.

#### Scenario: Issuing an execution contract

- **WHEN** the Control Plane authorizes a project execution
- **THEN** it issues an execution identity bound to that project, repository, workspace, and specification

### Requirement: Capability authorization

The Control Plane SHALL include in the execution contract only the capabilities and credential references authorized for that execution and project.

#### Scenario: Requesting extra capability

- **WHEN** an orchestrator or agent requests a capability outside the authorized contract
- **THEN** the Control Plane denies the request and records the denial

### Requirement: Timeout and cancellation

The execution contract SHALL define an execution-time limit and cancellation semantics, and the Control Plane SHALL record cancellation requests and their resulting outcome.

#### Scenario: Cancelling an execution

- **WHEN** an authorized actor cancels an active execution
- **THEN** the Control Plane records the request, reports a terminal or recoverable outcome, and preserves evidence references

### Requirement: Status reporting and evidence

The Control Plane SHALL record execution status transitions and evidence references reported by the orchestrator and SHALL evaluate reports against the authorized contract.

#### Scenario: Orchestrator reports a result

- **WHEN** an orchestration integration reports an execution result
- **THEN** the Control Plane validates it against the authorized execution and records the evaluated status

### Requirement: Failure and recovery semantics

The Control Plane SHALL record interruptions and failures and SHALL expose a recoverable state for authorized retry, cleanup, or abandonment.

#### Scenario: Interrupted execution

- **WHEN** an execution stops before reaching a terminal state
- **THEN** the Control Plane records the interruption and exposes a recoverable state for authorized review

### Requirement: Distinct lifecycle states

The Control Plane SHALL keep governance, specification, execution, Git, and delivery states distinct with explicit references rather than inferred equivalence.

#### Scenario: Pull request without execution success

- **WHEN** a pull request exists but its execution has not reported a successful governed outcome
- **THEN** the platform does not treat the pull request as proof of execution success

### Requirement: Orchestrator is an integration

The Control Plane SHALL remain the authoritative owner of execution state, and an orchestrator, including Hermes Agent, SHALL report results without owning persistent state.

#### Scenario: Replacing the orchestrator

- **WHEN** a project selects a different orchestrator integration
- **THEN** the Control Plane retains the execution records and lifecycle history independent of the previous orchestrator
