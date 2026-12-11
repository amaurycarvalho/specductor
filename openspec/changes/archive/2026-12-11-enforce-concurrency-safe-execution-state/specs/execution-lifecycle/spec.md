# Spec Delta

## ADDED Requirements

### Requirement: Concurrency-safe execution transitions

Every execution state transition SHALL use optimistic concurrency control or an equivalent database-enforced conditional update so that concurrent transitions cannot silently overwrite newer state.

#### Scenario: Concurrent terminal outcomes

- **WHEN** two independent transactions attempt different terminal transitions from the same execution version
- **THEN** at most one transition commits and the other reports a conflict without changing state

#### Scenario: Conflicting update

- **WHEN** an execution update is based on a stale version
- **THEN** the platform rejects it as a conflict and does not apply the transition

### Requirement: Concurrency-safe approval decisions

Approval decisions SHALL be bound to the approval version and SHALL reject concurrent or stale decisions that would overwrite an already resolved approval.

#### Scenario: Concurrent approval decisions

- **WHEN** two actors concurrently grant and reject the same pending approval
- **THEN** only one decision commits and the other is rejected as a conflict or already resolved

#### Scenario: Replayed decision

- **WHEN** a decision is replayed against a resolved approval
- **THEN** the approval remains unchanged and the replay is rejected

### Requirement: Terminal-state immutability

A terminal execution or approval state SHALL NOT be changed by a later transition, including through a direct persistence path.

#### Scenario: Overwriting terminal state

- **WHEN** a transition attempts to replace a terminal execution state with another state
- **THEN** the operation is rejected and the terminal record is unchanged

### Requirement: Unique and sequence-safe execution events

Execution events SHALL have a unique sequence within an execution attempt, every state-changing runtime event SHALL carry a meaningful ordering mechanism, and every durable event processing path SHALL record its message identity before acknowledging it.

#### Scenario: Duplicate sequence

- **WHEN** two events use the same execution, attempt, and sequence
- **THEN** the database rejects the duplicate sequence and state remains consistent

#### Scenario: State-changing event without ordering

- **WHEN** a state-changing runtime event has no meaningful sequence or equivalent ordering mechanism
- **THEN** it is rejected rather than allowed to bypass state-ordering checks

#### Scenario: Diagnostic event without sequence

- **WHEN** a diagnostic event has no runtime sequence number
- **THEN** message identity deduplicates it and it cannot change lifecycle state or bypass state-ordering protections

### Requirement: Canonical execution binding integrity

An execution SHALL reference a project, repository, and association that belong together, and PostgreSQL SHALL enforce the binding rather than relying only on application validation.

#### Scenario: Mismatched binding

- **WHEN** an execution is written with an association that does not belong to the stated project and repository
- **THEN** the database rejects the binding
