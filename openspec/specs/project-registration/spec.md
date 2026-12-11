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

### Requirement: Archived projects are read-only

The platform SHALL treat a project whose lifecycle state is `archived` as read-only and SHALL reject all content, configuration, and association mutations for that project, except for the lifecycle transitions explicitly allowed from `archived`.

#### Scenario: Renaming an archived project

- **WHEN** a caller requests a slug or display-name change for an `archived` project
- **THEN** the platform rejects the change and leaves the project unchanged

#### Scenario: Changing archived project configuration

- **WHEN** a caller requests a profile selection change for an `archived` project
- **THEN** the platform rejects the change and leaves the selections unchanged

#### Scenario: Associating a repository with an archived project

- **WHEN** a caller requests a new repository association for an `archived` project
- **THEN** the platform rejects the association

#### Scenario: De-associating a repository from an archived project

- **WHEN** a caller requests a standalone repository de-association for an `archived` project
- **THEN** the platform rejects the de-association independently of the removal lifecycle transition

### Requirement: Archived lifecycle transitions remain limited

From `archived`, the platform SHALL permit only the lifecycle transitions allowed by the project lifecycle model, and those transitions SHALL keep their existing guards; a removal transition MAY close active associations as part of removal rather than as a standalone de-association.

#### Scenario: Unarchiving an archived project

- **WHEN** an authorized actor requests the allowed `archived` to `active` transition with its required guards satisfied
- **THEN** the platform permits the transition and records it

#### Scenario: Removing an archived project

- **WHEN** an authorized actor requests removal of an `archived` project with its required guards satisfied
- **THEN** the platform permits the transition and closes active associations as part of removal

#### Scenario: Disallowed transition from archived

- **WHEN** a caller requests a transition from `archived` that the lifecycle model does not allow
- **THEN** the platform rejects it without changing state

### Requirement: Suspended projects are not read-only

Suspension SHALL block new executions but SHALL NOT by itself make a project read-only; non-lifecycle mutations for a `suspended` project SHALL be governed by authorization and the normal association guards rather than by lifecycle immutability.

#### Scenario: Mutating a suspended project

- **WHEN** an authorized caller requests a rename, profile selection change, or repository association for a `suspended` project
- **THEN** the platform does not reject the operation solely because the project is `suspended`

#### Scenario: New execution for a suspended project

- **WHEN** a new execution is requested for a `suspended` project
- **THEN** the platform rejects the execution while still permitting authorized non-lifecycle mutations

### Requirement: Archived immutability enforced at the domain boundary

The platform SHALL enforce the archived read-only rules consistently at the application and domain boundary so that bypassing a specific transport or presentation entry point cannot mutate an `archived` project.

#### Scenario: Bypassing the API layer

- **WHEN** an application service or domain operation attempts a prohibited mutation for an `archived` project directly, bypassing a transport endpoint
- **THEN** the platform rejects the mutation

### Requirement: Ordinary lookup excludes archived and removed projects

Ordinary project lookup SHALL NOT return `archived` or `removed` projects, including lookup by canonical identifier or slug, unless a privileged administrative or audit context is explicitly established at the application boundary.

#### Scenario: Ordinary lookup by identifier

- **WHEN** an ordinary caller looks up an `archived` or `removed` project by canonical identifier
- **THEN** the platform does not return the project through the ordinary lookup path

#### Scenario: Ordinary lookup by slug

- **WHEN** an ordinary caller resolves an `archived` or `removed` project slug through the ordinary lookup path
- **THEN** the platform does not return the project

### Requirement: Privileged administrative and audit lookup

The platform SHALL provide a privileged lookup path that is distinct from ordinary lookup and that SHALL allow authorized administrative and audit callers to read `archived` and `removed` project records and their history.

#### Scenario: Administrative lookup of a removed project

- **WHEN** an authorized administrative caller uses the privileged lookup path for a `removed` project
- **THEN** the platform returns the project record and its preserved history

#### Scenario: Audit lookup of an archived project

- **WHEN** an authorized audit caller uses the privileged lookup path for an `archived` project
- **THEN** the platform returns the project record and its lifecycle history

### Requirement: Privileged lookup enforces a trusted authorization decision

Project registration SHALL NOT implement authentication, authorization policy evaluation, or IAM. The application layer SHALL enforce a trusted authorization decision produced by the Control Plane authorization boundary (owned by `platform-security-governance`) before invoking any privileged project-registration repository operation, and SHALL NOT treat a valid `ActorContext` alone, an arbitrary parameter, flag, or scope string as authorization.

#### Scenario: Arbitrary access-scope parameter

- **WHEN** a caller supplies an ad hoc parameter such as an include-archived flag without a trusted authorization decision
- **THEN** the platform does not treat the parameter as authorization and does not expose excluded projects

#### Scenario: Fabricated or unverified actor context

- **WHEN** a caller supplies an `ActorContext` that is valid in structure but is not accompanied by a trusted authorization decision
- **THEN** project registration does not treat the actor context as proof of privilege and denies the privileged lookup

#### Scenario: Trusted authorization decision

- **WHEN** the Control Plane authorization boundary establishes a trusted administrative or audit decision covering the requested operation
- **THEN** the application layer permits the privileged lookup and does not re-evaluate authorization policy itself

#### Scenario: Enforcement before privileged access

- **WHEN** the application layer handles a privileged lookup
- **THEN** it validates the authorization decision before invoking the privileged repository operation

### Requirement: Privileged access is audited through the audit-trail contract

Privileged administrative and audit lookups SHALL be recorded through the `audit-trail` contract with the actor context and correlation identifiers, and denied privileged lookups SHALL be recorded as denials, without project registration redefining audit record fields.

#### Scenario: Recording privileged access

- **WHEN** a privileged lookup is authorized and performed
- **THEN** the access is recorded through the audit-trail contract with the actor context and correlation identifier

#### Scenario: Recording a privileged denial

- **WHEN** a privileged lookup is denied because authorization is absent or insufficient
- **THEN** the denial is recorded through the audit-trail contract

### Requirement: No reverse dependency from project registration

Project registration SHALL NOT acquire a dependency on orchestration, provisioning, or messaging to support lookup authorization, and SHALL depend only on the Control Plane security-governance authorization contract for privileged lookup.

#### Scenario: Dependency direction

- **WHEN** the privileged lookup authorization path is inspected
- **THEN** it depends on the Control Plane authorization contract and not on orchestration, provisioning, or a messaging transport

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
