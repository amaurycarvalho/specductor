# project-registration Specification

## Purpose

Defines how SpecDuctor registers independent projects, keeps repository identity separate from project associations, pins configuration profiles, governs project lifecycle, and relates projects to execution records.

## Requirements

### Requirement: Independent project registration

The platform SHALL register each project as an independent ownership boundary with project-scoped configuration, policy selections, and governance records.

#### Scenario: Registering a project

- **WHEN** an authorized administrator registers a project
- **THEN** the platform stores a distinct project record with its own profile selections and lifecycle state

#### Scenario: Duplicate project slug

- **WHEN** an administrator registers a project whose slug is already in use
- **THEN** the platform rejects the registration without modifying the existing project

### Requirement: Repository identity independent of project

The platform SHALL represent each repository as a canonical identity with its provider, external identifier, locator, and default branch, independent of any project association.

#### Scenario: Repository without an association

- **WHEN** a repository identity exists with no active project association
- **THEN** the platform retains the repository identity and its metadata

#### Scenario: Duplicate repository identity

- **WHEN** a repository identity with the same provider and external identifier is registered again
- **THEN** the platform reuses or rejects the duplicate identity rather than creating a second canonical identity

### Requirement: Project-repository association lifecycle

The platform SHALL model the project-repository relationship as an explicit association with an active or closed status, an association identifier, and start and end times.

#### Scenario: Creating an association

- **WHEN** an administrator associates a repository with a project
- **THEN** the platform records an active association with a new association identifier

#### Scenario: Closing an association

- **WHEN** an administrator detaches a repository
- **THEN** the platform closes the association, sets its end time, and retains the association history

#### Scenario: Re-association creates a new record

- **WHEN** a closed or detached repository is associated again
- **THEN** the platform creates a new association record rather than reopening or reusing the closed one

### Requirement: Single active association per repository

A repository SHALL have at most one active project association at a time, and an association SHALL bind exactly one project and one repository.

#### Scenario: Repository already actively associated

- **WHEN** an administrator associates a repository that is already actively associated with another project
- **THEN** the platform rejects the association without modifying either project

#### Scenario: Re-binding a detached repository

- **WHEN** an administrator associates a repository with no active association
- **THEN** the platform creates a new active association without allowing two active owners

### Requirement: Database-enforced association integrity

PostgreSQL SHALL enforce at most one active association per repository, at most one active primary association per project, preservation of closed association history, and prevention of reopening or re-parenting of closed associations; application-level validation alone SHALL NOT be sufficient.

#### Scenario: Rejecting a second active association

- **WHEN** two active associations for the same repository are written
- **THEN** PostgreSQL rejects the second even if application validation is bypassed or races

#### Scenario: Rejecting a second active primary

- **WHEN** two active primary associations for the same project are written
- **THEN** PostgreSQL rejects the second

#### Scenario: Closed history is immutable

- **WHEN** a closed association is written or updated to reopen or re-parent it
- **THEN** PostgreSQL prevents the change and the closed history is preserved

### Requirement: Repository de-association guards

The platform SHALL close a repository association only when the repository has no active executions, and de-association SHALL NOT delete the repository identity or its history.

#### Scenario: De-associating a repository

- **WHEN** an administrator de-associates a repository that has no active executions
- **THEN** the platform closes the association, revokes its credentials, cleans temporary data, and retains the repository identity and history

#### Scenario: De-association with active executions

- **WHEN** an administrator de-associates a repository that has active executions
- **THEN** the platform rejects the de-association and reports the active executions

### Requirement: Primary repository semantics

The primary designation SHALL belong to an active association, a project SHALL have at most one primary among its active associations, and a project MAY temporarily have no primary when no active association remains.

#### Scenario: Detaching a non-primary association

- **WHEN** a non-primary association closes
- **THEN** the existing primary association is unchanged

#### Scenario: Detaching the primary association

- **WHEN** the primary association closes and another active association exists
- **THEN** the platform promotes exactly one remaining active association

#### Scenario: No active association remains

- **WHEN** the last active association closes
- **THEN** the project has no primary and operations requiring a primary are rejected

### Requirement: Deterministic primary promotion

Primary promotion SHALL be deterministic and auditable: the platform SHALL choose the remaining active association with the earliest start time, breaking ties by the lexicographically smallest repository canonical identifier, and SHALL record the promotion.

#### Scenario: Promoting by earliest start

- **WHEN** the primary association closes and remaining active associations have different start times
- **THEN** the association with the earliest start time becomes primary

#### Scenario: Promoting by identifier tie-break

- **WHEN** remaining active associations share the earliest start time
- **THEN** the association with the lexicographically smallest repository canonical identifier becomes primary

#### Scenario: Auditing the promotion

- **WHEN** the platform promotes a primary association
- **THEN** it records the promotion in the audit trail

### Requirement: Pinned configuration profile selections

A project SHALL reference configuration and policy profiles through typed, pinned selections from the configuration profile registry and SHALL NOT inline profile values or use a floating reference.

#### Scenario: Storing a selection

- **WHEN** an administrator selects a profile for a project
- **THEN** the platform stores the profile type, profile identity, and exact version

#### Scenario: Floating reference

- **WHEN** a selection does not pin an explicit profile version
- **THEN** the platform rejects it

### Requirement: Registration fails closed on invalid references

Project registration SHALL require the four initial profile selections to resolve and SHALL reject registration when a required selection is missing, unresolvable, or inconsistent.

#### Scenario: Missing required selection

- **WHEN** a registration omits a required profile selection
- **THEN** the platform rejects the registration

#### Scenario: Unresolvable selection

- **WHEN** a required selection does not resolve to a known, valid profile version
- **THEN** the platform rejects the registration and reports the invalid reference

### Requirement: Project lifecycle states

A project SHALL have exactly one lifecycle state among `active`, `suspended`, `archived`, and `removed`, distinct from execution, specification, Git, and delivery states.

#### Scenario: Initial state

- **WHEN** a project is registered
- **THEN** its lifecycle state is `active`

#### Scenario: States are distinct

- **WHEN** an execution, specification, or Git state changes
- **THEN** the project lifecycle state is not changed implicitly

### Requirement: Authorized lifecycle transitions

Lifecycle transitions SHALL follow the allowed transitions and SHALL require an authorized actor context and the stated guards.

#### Scenario: Suspending a project

- **WHEN** an authorized actor suspends an active project
- **THEN** the platform moves it to `suspended` and records the reason

#### Scenario: Invalid transition

- **WHEN** a requested transition is not allowed from the current state
- **THEN** the platform rejects it without changing state

#### Scenario: Archiving with active executions

- **WHEN** an administrator archives a project that has active executions
- **THEN** the platform rejects the archive and reports the active executions

### Requirement: Project lifecycle visibility

The platform SHALL limit default listings to `active` and `suspended` projects and SHALL expose `archived` and `removed` projects only to authorized admin and audit queries.

#### Scenario: Default listing

- **WHEN** a non-admin lists projects
- **THEN** the result excludes `archived` and `removed` projects

#### Scenario: Audit visibility

- **WHEN** an authorized audit query runs
- **THEN** it can include `archived` and `removed` projects and their lifecycle records

### Requirement: Idempotent lifecycle transitions

Repeating a completed lifecycle transition with the same actor and intent SHALL NOT produce a duplicate state change or audit event.

#### Scenario: Repeating a transition

- **WHEN** a completed lifecycle transition is requested again for the same transition and intent
- **THEN** the platform reports the existing outcome without a duplicate effect

### Requirement: Lifecycle audit

Every lifecycle transition and primary promotion SHALL be recorded in the audit trail with the initiating actor context.

#### Scenario: Recording a transition

- **WHEN** a lifecycle transition succeeds
- **THEN** the platform records an audit event with the actor context and outcome

### Requirement: Execution relationship references

Execution records SHALL reference the project, repository identity, and association by canonical identifier, and SHALL keep workspace, specification, GitHub issue, and pull request as external references distinct from project records.

#### Scenario: Referencing execution context

- **WHEN** an execution record is created by its owning capability
- **THEN** it references the project, repository, and association by canonical identifier

#### Scenario: Git references are not records

- **WHEN** a GitHub issue or pull request is linked to an execution
- **THEN** the platform keeps it as an external reference rather than a project or execution record substitute

### Requirement: Canonical identifiers for correlation

The platform SHALL expose stable canonical project, repository, and association identifiers for correlation and SHALL NOT introduce broker-specific concepts into the project domain model.

#### Scenario: Correlating an operation

- **WHEN** an asynchronous platform operation references a project or repository
- **THEN** it can use the canonical identifier rather than a mutable slug or locator

#### Scenario: Broker-neutral domain

- **WHEN** the project domain model is defined
- **THEN** it contains no RabbitMQ, exchange, queue, routing-key, Outbox, or Inbox concepts

### Requirement: Project-scoped persistent identity

Every persistent record owned by a project SHALL carry exactly one project identity, and project queries SHALL return only records for the requested project.

#### Scenario: Listing project records

- **WHEN** a query reads project-owned records for a project
- **THEN** the platform returns only records belonging to that project

#### Scenario: Missing project identity

- **WHEN** a project-owned record is written without a project identity
- **THEN** the platform rejects the write

### Requirement: Safe project removal

Project removal SHALL require an authorized decision and SHALL be rejected while the project has active executions, and removal SHALL NOT delete repository identities or association history.

#### Scenario: Removal with active executions

- **WHEN** an administrator requests removal of a project with active executions
- **THEN** the platform rejects the removal and reports the active executions

#### Scenario: Removal preserves identity and history

- **WHEN** an authorized removal succeeds
- **THEN** the platform closes active associations and retains repository identities, association history, and audit evidence

### Requirement: Removed identity is terminal

A removed project SHALL be terminal for its operational identity, and its canonical identifier and slug SHALL NOT be reused by default.

#### Scenario: Reactivating a removed project

- **WHEN** a caller requests a transition from `removed` to another state
- **THEN** the platform rejects it

#### Scenario: Reusing a removed identity

- **WHEN** a registration attempts to reuse a removed project's canonical identifier or slug
- **THEN** the platform rejects it by default
