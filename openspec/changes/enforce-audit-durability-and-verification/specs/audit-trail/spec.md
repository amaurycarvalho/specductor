# Spec Delta

## Purpose

Strengthens audit durability so that required audit failures use an explicit durable incident recorder, denial records have explicit transaction ownership, and asynchronous audit handoff is explicitly owned by orchestration, while preserving the distinction between audit records and operational logs.

## ADDED Requirements

### Requirement: Required audit failures use an explicit durable incident recorder

When a required audit record cannot be durably written, the platform SHALL route the failure to an explicit incident recorder whose production implementation is durable, and a silent no-op incident recorder SHALL NOT satisfy the audit durability contract.

#### Scenario: Production composition with no-op incident recorder

- **WHEN** the production composition is configured with an incident recorder that discards incidents
- **THEN** the configuration does not satisfy the durability contract and the platform rejects or fails the composition

#### Scenario: Audit write fails and incident is recorded

- **WHEN** a required audit record cannot be durably written and an incident recorder is available
- **THEN** the platform durably records the incident and does not report the audited operation as successful

### Requirement: Combined audit and incident failure stays observable

When both the required audit write and the incident recording fail, the platform SHALL NOT report the audited operation as successful and SHALL surface the failure as an explicit operational error rather than silently losing it.

#### Scenario: Both audit and incident recording fail

- **WHEN** the required audit write fails and the incident recorder also fails
- **THEN** the operation is not reported as successful and the failure is surfaced as an operational error

#### Scenario: No false success record

- **WHEN** both the audit write and incident recording fail
- **THEN** the platform does not create a successful audit record for the operation

### Requirement: Incidents are not a substitute for audit records

An incident record SHALL remain operational evidence distinct from an audit record, and incident recording SHALL NOT be used to satisfy the requirement for a missing audit record.

#### Scenario: Incident versus audit record

- **WHEN** an incident is recorded because a required audit write failed
- **THEN** the incident is treated as operational evidence and does not stand in for the required audit record

### Requirement: Denial records have explicit transaction ownership

The application service that produces denial or accountability records SHALL own the transaction boundary that persists them, SHALL commit or roll back the required audit record with its business transaction, and SHALL NOT rely on undocumented caller behavior to commit a required audit record.

#### Scenario: Denial committed with the transaction

- **WHEN** a denial record is written within the application service's transaction and the transaction commits
- **THEN** the denial is durably recorded before it is reported as recorded

#### Scenario: Denial transaction rolls back

- **WHEN** the application service's transaction rolls back
- **THEN** the denial is not reported as durably recorded and no denial record is persisted

#### Scenario: Denial persistence fails

- **WHEN** the denial record cannot be durably persisted or committed
- **THEN** the denial is not reported as successfully recorded, the failure is treated as an operational failure rather than successful audit completion, and it follows the incident requirement

#### Scenario: No undocumented caller commit

- **WHEN** a caller invokes the denial path
- **THEN** the application service, not the caller, is responsible for committing the required audit record

### Requirement: No second transaction manager

The audit trail SHALL use the existing PostgreSQL transaction boundary for denial records and SHALL NOT introduce a second transaction manager or an unnecessary persistence abstraction.

#### Scenario: Single transaction boundary

- **WHEN** a denial and its business effect are written together
- **THEN** they commit or roll back through the same PostgreSQL transaction boundary

### Requirement: Asynchronous audit handoff is orchestration-owned

Durable asynchronous handoff for audit events SHALL be owned by Control Plane orchestration through its Transactional Outbox and Inbox mechanisms; the audit trail SHALL define record content and asynchronous phase semantics and SHALL reference orchestration for delivery rather than reimplementing it, so required audit events are not lost between a PostgreSQL state change and asynchronous publication.

#### Scenario: Committing audit intent with the state change

- **WHEN** a state change requires an asynchronous audit record
- **THEN** the audit intent is committed durably with the state change and published through the orchestration-owned handoff after commit

#### Scenario: Recovering an unpublished audit event

- **WHEN** the process or transport fails after commit but before the audit event is published
- **THEN** orchestration recovers the pending event from its durable Outbox and publishes it later

#### Scenario: Duplicate asynchronous delivery

- **WHEN** an audit event is delivered more than once
- **THEN** idempotent consumption records the audit event once

#### Scenario: Correlation and causation preserved

- **WHEN** an audit event crosses asynchronous processing
- **THEN** its correlation and causation relationships are preserved across the handoff

#### Scenario: At-least-once not exactly-once

- **WHEN** asynchronous audit delivery guarantees are described
- **THEN** they are stated as at-least-once with idempotent handling rather than exactly-once, with PostgreSQL authoritative and RabbitMQ as transport

### Requirement: Audit idempotency and duplicates are verified

The audit trail test suite SHALL verify duplicate audit operations and idempotency behavior, including concurrent duplicate operations and persistence or commit failures, using PostgreSQL-backed tests where persistence is involved, so that a retried or duplicated operation does not append duplicate audit events and a failed commit records no audit event.

#### Scenario: Duplicate audit operation

- **WHEN** the same audit operation is submitted more than once
- **THEN** the platform records a single audit event for the operation

#### Scenario: Concurrent duplicate operations

- **WHEN** two independent transactions submit the same audit operation concurrently
- **THEN** the uniqueness of the operation key plus action prevents a duplicate audit event and the outcome is deterministic

#### Scenario: Persistence or commit failure

- **WHEN** persisting or committing an audit event fails
- **THEN** no audit event is recorded and the failure follows the incident requirement

#### Scenario: Deterministic PostgreSQL tests

- **WHEN** the concurrency tests run
- **THEN** they use independent PostgreSQL transactions, coordinate explicitly, and do not rely on arbitrary timing or sleeps
