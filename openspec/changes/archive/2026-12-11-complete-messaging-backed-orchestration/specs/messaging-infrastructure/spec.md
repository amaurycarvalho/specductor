# Spec Delta

## ADDED Requirements

### Requirement: Single-transaction Inbox handler contract

A message consumer handler that changes persistent state SHALL participate in the same PostgreSQL unit of work as its Inbox record, and the delivery SHALL be acknowledged only after that transaction commits.

#### Scenario: Successful handler

- **WHEN** a handler applies a state change and the Inbox record in one transaction
- **THEN** the transaction commits before the delivery is acknowledged

#### Scenario: Handler failure

- **WHEN** a handler fails before its transaction commits
- **THEN** the business change and Inbox record roll back and the delivery remains eligible for retry

#### Scenario: Handler commits independently

- **WHEN** a handler attempts to commit its own business transaction before the Inbox record commits
- **THEN** the consumer contract rejects that usage rather than acknowledging a split transaction

### Requirement: Explicit application and transport ownership

Application messaging orchestration SHALL own command/event wiring, handler transaction boundaries, and idempotent effects; RabbitMQ infrastructure SHALL own broker connection, topology declarations, confirmations, acknowledgements, retries, and reconnection.

#### Scenario: Responsibility review

- **WHEN** messaging responsibilities are inspected
- **THEN** application code depends on the platform broker abstraction and RabbitMQ details remain in infrastructure

#### Scenario: RabbitMQ deferred

- **WHEN** the real RabbitMQ adapter is not implemented in this change
- **THEN** the platform does not claim RabbitMQ-backed reliability and the RabbitMQ integration is tracked by a separate focused change
