# audit-trail Specification

## Purpose

Defines a persistent, append-only Control Plane audit trail that attributes every audited action to an actor, correlates it to its originating operation, and preserves evidence independently of the lifecycle of the audited entity.

## Requirements

### Requirement: Append-only audit trail

The Control Plane SHALL record audit events in an append-only store; existing audit records SHALL NOT be modified or deleted by normal operations.

#### Scenario: Recording an event

- **WHEN** an auditable action occurs
- **THEN** the platform appends a new audit record and does not alter prior records

#### Scenario: Attempting to mutate history

- **WHEN** a normal operation attempts to update or delete an audit record
- **THEN** the platform rejects the mutation

### Requirement: Persistent audit ownership

The Control Plane SHALL own audit persistence as durable platform state rather than treating audit as ephemeral process output.

#### Scenario: Restart survival

- **WHEN** the Control Plane restarts
- **THEN** previously recorded audit events remain available

### Requirement: Minimum audit record

Each audit record SHALL include an event identifier, entity type and identifier, action, actor context, timestamp, outcome, `correlation_id`, and relevant contextual metadata.

#### Scenario: Complete audit record

- **WHEN** an audit event is written
- **THEN** it contains every required field, with actor context supplied by the shared actor contract

### Requirement: Actor attribution

Every audit record SHALL attribute the action to an actor context and SHALL NOT record an anonymous origin for an attributable action.

#### Scenario: Attributed event

- **WHEN** an attributed operation is audited
- **THEN** the audit record references the actor context that initiated it

#### Scenario: Missing actor

- **WHEN** an attributable action lacks valid actor context
- **THEN** the platform records the accountability failure and does not attribute the action anonymously

### Requirement: Correlation with the originating operation

Each audit record SHALL carry the platform `correlation_id` that links it to the originating operation, and replayed or duplicate work SHALL NOT create duplicate audit events for the same operation.

#### Scenario: Correlating an event

- **WHEN** an operation produces one or more audit events
- **THEN** each event carries the operation's `correlation_id`

#### Scenario: Replay does not duplicate

- **WHEN** an operation is retried idempotently
- **THEN** the platform does not append a second audit event for the same completed operation

### Requirement: Failed operation outcomes

The audit trail SHALL record failed audited operations, including their outcome and failure context, rather than dropping them.

#### Scenario: Audited operation fails

- **WHEN** an audited operation fails
- **THEN** the platform records the failure outcome and its context

#### Scenario: Audit write failure

- **WHEN** the audit record cannot be written for a required audit event
- **THEN** the platform treats this as an incident and does not silently lose the evidence

### Requirement: Transactional audit consistency

When a business state change and its required audit record belong to the same PostgreSQL transactional boundary, the platform SHALL commit or roll back them together.

#### Scenario: Committing together

- **WHEN** a transaction containing a business state change and its required audit record commits
- **THEN** both the business change and the audit record are durably persisted

#### Scenario: Rolling back together

- **WHEN** a transaction containing a business state change and its required audit record rolls back
- **THEN** neither the business change nor the audit record is persisted

### Requirement: No success before durable audit

An operation requiring auditability SHALL NOT be reported successful before its required audit record is durably committed, and a successful audit record SHALL NOT describe a business operation that was rolled back.

#### Scenario: Audit write failure blocks success

- **WHEN** the required audit record cannot be durably committed
- **THEN** the operation is not reported as successful

#### Scenario: Rolled-back operation has no success record

- **WHEN** a business operation is rolled back
- **THEN** no successful audit record for that operation is persisted

### Requirement: Asynchronous audit phases and durable handoff

For asynchronous operations, the platform SHALL distinguish acceptance, lifecycle transition, and final outcome audit records, and when an operation crosses a transactional boundary it SHALL use a durable handoff and recoverable processing.

#### Scenario: Acceptance record

- **WHEN** an asynchronous operation is accepted
- **THEN** an acceptance audit record is durably committed before processing continues

#### Scenario: Outcome record

- **WHEN** the asynchronous operation reaches a final outcome
- **THEN** the outcome is recorded as a separate audit record correlated by `correlation_id`

#### Scenario: Cross-boundary handoff

- **WHEN** an operation crosses a transaction or transport boundary
- **THEN** a durable handoff ensures no required audit record is lost and processing is recoverable

### Requirement: Access and visibility

Audit records SHALL be readable according to applicable authorization policy, and administrative and audit queries SHALL be able to include records for entities that are no longer operationally available.

#### Scenario: Authorized audit query

- **WHEN** an authorized auditor queries audit records
- **THEN** the platform returns the records permitted by policy

#### Scenario: Unauthorized access

- **WHEN** an unauthorized caller queries audit records
- **THEN** the platform denies access and records the denial

### Requirement: Retention and preservation

Audit records SHALL be retained according to the retention policy and SHALL NOT be erased when an audited entity such as a project is removed.

#### Scenario: Preserving evidence after removal

- **WHEN** an audited project is removed
- **THEN** its audit evidence remains available to authorized audit queries

#### Scenario: Retention boundary

- **WHEN** an audit record reaches the end of its retention period
- **THEN** its disposition follows the documented retention policy rather than ad hoc deletion

### Requirement: Audit is distinct from logs

Audit records SHALL remain distinct from application logs and execution logs, with separate purpose and retention rules.

#### Scenario: Distinguishing records

- **WHEN** the platform records a governed action
- **THEN** the audit record is stored and governed separately from application and execution logs
