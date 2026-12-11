# Spec Delta

## Purpose

Strengthens the project-registration association model so that closed associations are fully immutable historical records enforced by PostgreSQL, defines the temporal semantics of association timestamps, and adds concurrency verification that database constraints remain authoritative under racing transactions.

## ADDED Requirements

### Requirement: Association temporal semantics

Association timestamps SHALL represent comparable, timezone-aware instants persisted and compared in UTC. `began_at` SHALL be the instant the association became effective and `ended_at` SHALL be the instant it ceased to be effective. An active association SHALL have a null `ended_at`; a closed association SHALL have a non-null `ended_at`.

#### Scenario: Timezone-aware instants

- **WHEN** an association is written
- **THEN** `began_at` and any `ended_at` are timezone-aware and stored in UTC

#### Scenario: Active association has no end time

- **WHEN** an association is active
- **THEN** its `ended_at` is null

#### Scenario: Closed association has an end time

- **WHEN** an association is closed
- **THEN** its `ended_at` is non-null and at least as late as `began_at`

### Requirement: Closed associations are fully immutable historical records

After an association becomes `closed`, the platform SHALL reject any modification to that association record, including `began_at`, `ended_at`, `is_primary`, project identity, repository identity, any persisted actor reference, status, and any other association field, while allowing the single transition that closes an active association.

#### Scenario: Updating a closed association timestamp

- **WHEN** an update attempts to change `began_at` or `ended_at` on a closed association
- **THEN** PostgreSQL rejects the update and the historical record is unchanged

#### Scenario: Updating a closed association primary flag

- **WHEN** an update attempts to change `is_primary` on a closed association
- **THEN** PostgreSQL rejects the update

#### Scenario: Re-parenting a closed association

- **WHEN** an update attempts to change the `project_id` or `repository_id` of a closed association
- **THEN** PostgreSQL rejects the update

#### Scenario: Reopening a closed association

- **WHEN** an update attempts to change a closed association's status back to `active`
- **THEN** PostgreSQL rejects the update

### Requirement: Database enforcement agrees with application behavior

The platform SHALL enforce closed-association immutability with a PostgreSQL trigger or constraint rather than relying exclusively on application-level validation, and the application behavior SHALL agree with the database enforcement. The trigger SHALL allow the legitimate active-to-closed transition and reject every update once the row is closed.

#### Scenario: Direct database mutation

- **WHEN** a direct database update bypasses the application and modifies a closed association
- **THEN** the database trigger or constraint rejects it

#### Scenario: Legitimate closure allowed

- **WHEN** an active association is updated once to set `status` to `closed` and its `ended_at`
- **THEN** the trigger permits the transition

#### Scenario: Application error translation

- **WHEN** the database rejects a closed-association mutation
- **THEN** the application translates the rejection into a meaningful domain error rather than masking it as success

### Requirement: Closed-association timestamp ordering

The platform SHALL enforce a database check constraint requiring that, whenever `ended_at` is not null, `ended_at` is greater than or equal to `began_at`.

#### Scenario: Invalid closed interval

- **WHEN** a write would produce a closed association whose `ended_at` is earlier than its `began_at`
- **THEN** the database rejects the write

### Requirement: Historical associations remain readable

The platform SHALL preserve read access to closed associations that are not deleted, and immutability SHALL NOT prevent querying historical associations.

#### Scenario: Reading closed history

- **WHEN** an authorized caller reads associations that have been closed
- **THEN** the platform returns the closed records and their preserved fields

### Requirement: Concurrency verified with PostgreSQL integration tests

The project-registration test suite SHALL include PostgreSQL integration tests that use independent database transactions to exercise concurrent association creation, primary-association changes, de-association, and attempted modification of closed rows, and SHALL verify that database constraints remain authoritative under concurrent execution rather than relying exclusively on mocks or SQLite.

#### Scenario: Concurrent association attempts

- **WHEN** two independent transactions concurrently attempt to associate the same repository with different projects
- **THEN** PostgreSQL permits at most one active association and rejects the other

#### Scenario: Concurrent primary establishment

- **WHEN** two independent transactions concurrently attempt to establish or change the primary association for the same project
- **THEN** PostgreSQL permits at most one active primary association and rejects the other

#### Scenario: Concurrent de-association

- **WHEN** independent transactions concurrently attempt to close the same or competing associations
- **THEN** the final persisted state satisfies the active-association and primary invariants

#### Scenario: Concurrent modification of a closed row

- **WHEN** an independent transaction attempts to modify a closed association while other transactions proceed
- **THEN** PostgreSQL rejects the modification and the historical record is unchanged

#### Scenario: Final persisted state is correct

- **WHEN** concurrent transactions complete
- **THEN** the persisted state satisfies all uniqueness and immutability constraints

#### Scenario: Rollback leaves no partial state

- **WHEN** a concurrent transaction that loses a race rolls back
- **THEN** no partial association state from that transaction remains

#### Scenario: Deterministic tests

- **WHEN** the concurrency tests run
- **THEN** they rely on explicit transaction coordination rather than arbitrary timing or sleeps and produce deterministic results

### Requirement: Concurrent failures map to domain outcomes

The platform SHALL translate database uniqueness and integrity violations under concurrent execution into meaningful domain or application conflict outcomes, and SHALL NOT mask unrelated database errors as conflict conditions.

#### Scenario: Conflict translation

- **WHEN** a concurrent write loses a uniqueness race
- **THEN** the platform reports a domain conflict rather than a generic failure

#### Scenario: Unrelated database error

- **WHEN** a concurrent write fails for a reason unrelated to the association uniqueness constraints
- **THEN** the platform surfaces the underlying error instead of reporting it as a conflict

### Requirement: Database and application guarantees are distinguished

The platform SHALL distinguish guarantees enforced by database constraints and triggers from conflict handling performed in the application, and SHALL NOT rely on application logic for invariants that the database must enforce.

#### Scenario: Documenting the guarantee

- **WHEN** association integrity is verified
- **THEN** the evidence identifies which guarantee is database-enforced and which is application-level conflict handling
