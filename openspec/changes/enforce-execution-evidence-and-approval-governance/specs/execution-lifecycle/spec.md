# Spec Delta

## ADDED Requirements

### Requirement: Terminal execution evidence

Successful and failed terminal execution outcomes SHALL require validated evidence correlated with the execution, attempt, governed operation, and runtime report.

#### Scenario: Successful completion with evidence

- **WHEN** a runtime reports successful completion with valid correlated evidence
- **THEN** the Control Plane records the governed success outcome and evidence references

#### Scenario: Completion without evidence

- **WHEN** a runtime reports success without valid correlated evidence
- **THEN** the Control Plane rejects the terminal transition and does not record success

#### Scenario: Failure evidence

- **WHEN** a runtime reports failure with valid correlated evidence
- **THEN** the Control Plane records the governed failure outcome and evidence

### Requirement: Runtime rejection after authorization

A runtime rejection after authorization SHALL transition the execution to an explicit governed failure or recoverable state rather than leaving it stranded in a non-terminal state.

#### Scenario: Rejection after dispatch

- **WHEN** the runtime rejects an authorized execution
- **THEN** the Control Plane records the rejection and moves the execution to the defined failure state

#### Scenario: Received state persistence

- **WHEN** an execution request is accepted for authorization
- **THEN** the received state is persisted so rejection can be represented without relying on an unpersisted state

### Requirement: Approval lifecycle and binding

An approval SHALL be bound to an execution, attempt, and governed operation, and SHALL follow a defined pending, granted, or rejected lifecycle before the governed operation proceeds.

#### Scenario: Approval required

- **WHEN** a governed operation requires approval and no valid approval exists
- **THEN** the operation does not proceed

#### Scenario: Approval for a terminal execution

- **WHEN** an approval decision is attempted for a terminal or otherwise ineligible execution
- **THEN** the decision is rejected

#### Scenario: Runtime request is not approval

- **WHEN** an orchestration runtime requests approval or clarification
- **THEN** the Control Plane records a pending request and does not treat the request as an approval

#### Scenario: Authorized response

- **WHEN** an authorized human decision is persisted
- **THEN** only the authorized decision is communicated back through the orchestration interface

### Requirement: Approval decision integrity

The Control Plane SHALL reject self-approval, replayed decisions, fabricated decisions, and decisions not correlated with the pending approval, without changing the resolved approval.

#### Scenario: Self-approval

- **WHEN** the runtime or requesting actor attempts to approve its own request
- **THEN** the decision is rejected and audited

#### Scenario: Replayed decision

- **WHEN** a decision is replayed against a resolved approval
- **THEN** the approval remains unchanged and the replay is rejected

#### Scenario: Uncorrelated decision

- **WHEN** an approval decision cannot be correlated with a pending approval for the execution and operation
- **THEN** the decision is rejected and recorded

### Requirement: Execution audit correlation and entity typing

Execution acceptance, lifecycle, approval, eligibility, and denial audit records SHALL carry the execution correlation identifier and the correct entity type and identity.

#### Scenario: Approval audit correlation

- **WHEN** an approval decision is recorded
- **THEN** its audit record carries the execution correlation identifier

#### Scenario: Eligibility denial audit

- **WHEN** an execution is denied because the project is ineligible
- **THEN** the audit record identifies the correct entity rather than mislabeling a project as an execution
