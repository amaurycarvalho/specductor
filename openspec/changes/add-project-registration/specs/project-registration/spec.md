# Spec Delta

## Purpose

Defines how SpecDuctor registers independent projects, associates repositories, and records project-scoped governed execution records.

## ADDED Requirements

### Requirement: Independent project registration

The platform SHALL register each project as an independent ownership boundary with project-scoped configuration, policy references, and governance records.

#### Scenario: Registering a project

- **WHEN** an authorized administrator registers a project
- **THEN** the platform stores a distinct project record with its own configuration and policy references

#### Scenario: Duplicate project slug

- **WHEN** an administrator registers a project whose slug is already in use
- **THEN** the platform rejects the registration without modifying the existing project

### Requirement: Repository association

The platform SHALL associate one or more repositories with a project and SHALL keep the project and repository as distinct records.

#### Scenario: Initial single-repository project

- **WHEN** a project is registered under the initial profile
- **THEN** the platform records one primary repository associated with the project

#### Scenario: Adding a second repository

- **WHEN** an administrator associates an additional repository with a project
- **THEN** the platform records it under the same project without merging the two repositories

### Requirement: Repository de-association

The platform SHALL de-associate a repository from a project without deleting its canonical identity or history when the repository has no active executions and the project retains at least one repository while active or suspended.

#### Scenario: De-associating a repository

- **WHEN** an administrator de-associates a repository that has no active executions and another repository remains with the project
- **THEN** the platform marks the repository detached, revokes its credentials, cleans its temporary data, and retains its history

#### Scenario: De-association with active executions

- **WHEN** an administrator de-associates a repository that has active executions
- **THEN** the platform rejects the de-association and reports the active executions

#### Scenario: De-associating the last repository

- **WHEN** de-association would leave an active or suspended project with no repository
- **THEN** the platform rejects the de-association

### Requirement: Repository re-association

The platform SHALL allow a detached repository to be associated with a project while preserving its canonical identity and prior history, and SHALL reject a repository actively associated with another project.

#### Scenario: Re-associating a detached repository

- **WHEN** an administrator associates a detached repository with a project
- **THEN** the platform preserves its canonical identity, records the new association, and retains its prior history

#### Scenario: Rejecting an actively associated repository

- **WHEN** an administrator associates a repository that is actively associated with another project
- **THEN** the platform rejects the association without modifying either project

### Requirement: Distinct project and execution domain concepts

The platform SHALL model Project, Repository, Execution Request, Execution Session, Workspace, Specification, GitHub Issue, and Pull Request as distinct concepts with explicit relationships, and SHALL NOT conflate them.

#### Scenario: Distinguishing execution concepts

- **WHEN** an authorized execution is recorded
- **THEN** the platform stores an Execution Request and Execution Session with workspace and specification references without representing any of them as a GitHub Issue or Pull Request

#### Scenario: Multiple repositories per project

- **WHEN** a project owns more than one repository
- **THEN** the platform keeps each repository as a distinct record under the same project

### Requirement: Orchestration runtime session is a correlated reference

The platform SHALL treat an orchestration runtime session identity as an attribute correlated through the Control Plane integration contract, not as the authoritative Execution Session record.

#### Scenario: Replacing the orchestration runtime

- **WHEN** a project changes its orchestration runtime
- **THEN** the platform retains its Execution Request, Execution Session, workspace, evidence, and audit records

### Requirement: Governed execution records

The platform SHALL record a governed execution request and execution session scoped to exactly one project and repository, with references to its workspace and specification.

#### Scenario: Recording an execution request

- **WHEN** an authorized execution request is accepted for a project
- **THEN** the platform persists the request and its session with project, repository, workspace, and specification references

#### Scenario: Execution record without project

- **WHEN** an execution record is created without a project identity
- **THEN** the platform rejects the record

### Requirement: Messaging correlation identity

The platform SHALL expose stable canonical project, repository, execution request, and execution session identifiers for asynchronous message correlation, and SHALL NOT introduce broker-specific concepts into the project domain model.

#### Scenario: Correlating an asynchronous message

- **WHEN** an asynchronous platform operation references a project or execution
- **THEN** it can use the stable canonical identifiers rather than a mutable slug or locator

#### Scenario: Keeping the domain broker-neutral

- **WHEN** the project domain model is defined
- **THEN** it contains no RabbitMQ, exchange, queue, routing-key, Outbox, or Inbox concepts

### Requirement: Project-scoped persistent identity

Every persistent record owned by a project SHALL carry exactly one project identity.

#### Scenario: Listing project records

- **WHEN** a query reads projects, repositories, or execution records for a project
- **THEN** the platform returns only records belonging to that project

### Requirement: Safe project removal

The platform SHALL require an authorized decision before removing a project and SHALL NOT remove a project that owns active execution records.

#### Scenario: Removing a project with active executions

- **WHEN** an administrator requests removal of a project with active executions
- **THEN** the platform rejects the removal and reports the active executions

#### Scenario: Removing a project with repositories

- **WHEN** an authorized removal of a project succeeds
- **THEN** the platform detaches all of its repositories and retains their history
