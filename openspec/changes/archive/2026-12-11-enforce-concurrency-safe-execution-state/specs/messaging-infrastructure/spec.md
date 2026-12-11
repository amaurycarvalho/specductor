# Spec Delta

## ADDED Requirements

### Requirement: Concurrency-safe Inbox deduplication

Inbox deduplication SHALL remain correct when the same message is processed concurrently by independent consumers or transactions, and duplicate delivery SHALL not produce duplicate business effects.

#### Scenario: Concurrent duplicate delivery

- **WHEN** two consumers concurrently process the same message identity
- **THEN** at most one business effect commits and the duplicate is acknowledged or rejected idempotently

#### Scenario: Inbox conflict

- **WHEN** an Inbox insert loses a uniqueness race
- **THEN** the consumer treats the message as already processed and does not repeat the business operation
