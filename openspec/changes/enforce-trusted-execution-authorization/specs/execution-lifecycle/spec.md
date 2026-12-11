# Spec Delta

## MODIFIED Requirements

### Requirement: Capability authorization

The Control Plane SHALL include in the execution contract only the capabilities and credential references authorized by a trusted project and operation policy decision, and SHALL reject requested capabilities that exceed that decision.

#### Scenario: Requesting extra capability

- **WHEN** an orchestrator or agent requests a capability outside the authorized contract
- **THEN** the Control Plane denies the request and records the denial

#### Scenario: Caller-supplied policy

- **WHEN** a caller supplies its own policy or capability claim
- **THEN** the Control Plane ignores it as authorization and uses only the trusted decision

#### Scenario: Narrowing authorized capabilities

- **WHEN** a trusted decision authorizes a capability set
- **THEN** the issued execution contract contains no capability beyond that set

## ADDED Requirements

### Requirement: Authorization for every execution operation

Execution request, cancellation, runtime report processing, recovery, reconciliation, approval request, and approval decision SHALL require a trusted authorization decision for the actor, project, operation, and target.

#### Scenario: Cancelling another project's execution

- **WHEN** an actor without project scope attempts to cancel an execution
- **THEN** the Control Plane denies the cancellation and records the denial

#### Scenario: Reporting for an unauthorized project

- **WHEN** a runtime report is not authorized for the execution's project and actor scope
- **THEN** the Control Plane rejects the report without changing state

#### Scenario: Recovery decision

- **WHEN** an actor requests retry, cleanup, or abandonment without authorization
- **THEN** the Control Plane denies the recovery decision and records the denial

### Requirement: Authorization decision validation

The execution application layer SHALL validate that a trusted decision covers the requested actor, project, operation, and target before applying the operation, and SHALL reject missing, mismatched, or expired decisions.

#### Scenario: Mismatched decision

- **WHEN** a decision covers a different actor, project, operation, or target than the request
- **THEN** the application rejects the operation and records the denial

#### Scenario: Missing decision

- **WHEN** no trusted decision is available for an execution operation
- **THEN** the application fails closed and does not mutate execution state

### Requirement: Execution authorization denial audit

Execution authorization denials SHALL be recorded through the audit-trail contract with the actor, correlation identifier, attempted operation, target, and denial outcome.

#### Scenario: Recording a denial

- **WHEN** an execution operation is denied
- **THEN** the audit trail records the denial with the relevant actor and correlation identifiers
