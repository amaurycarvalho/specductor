# Spec Delta

## Purpose

Refines the project-registration lifecycle so that `archived` projects are explicitly read-only, `suspended` semantics are distinguished from `archived`, and ordinary project lookup is separated from privileged administrative and audit lookup.

## ADDED Requirements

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
