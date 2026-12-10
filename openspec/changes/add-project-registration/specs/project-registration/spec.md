# Spec Delta

## Purpose

Defines how SpecDuctor registers independent projects, associates repositories, and records project-scoped governed execution records.

## ADDED Requirements

### Requirement: Independent project registration

The platform SHALL register each project as an independent ownership boundary with project-scoped configuration, policy references, and governance records.

#### Scenario: Registering a project

- **WHEN** an authorized administrator registers a project
- **THEN** the platform stores a distinct project record with its own configuration and policy references

#### Scenario: Duplicate project identity

- **WHEN** an administrator registers a project whose identity already exists
- **THEN** the platform rejects the duplicate registration without modifying the existing project

### Requirement: Repository association

The platform SHALL associate one or more repositories with a project and SHALL keep the project and repository as distinct records.

#### Scenario: Initial single-repository project

- **WHEN** a project is registered under the initial profile
- **THEN** the platform records one primary repository associated with the project

#### Scenario: Adding a second repository

- **WHEN** an administrator associates an additional repository with a project
- **THEN** the platform records it under the same project without merging the two repositories

### Requirement: Governed execution records

The platform SHALL record a governed execution request and execution session scoped to exactly one project and repository, with references to its workspace and specification.

#### Scenario: Recording an execution request

- **WHEN** an authorized execution request is accepted for a project
- **THEN** the platform persists the request and its session with project, repository, workspace, and specification references

#### Scenario: Execution record without project

- **WHEN** an execution record is created without a project identity
- **THEN** the platform rejects the record

### Requirement: Project-scoped persistent identity

Every persistent record owned by this capability SHALL carry exactly one project identity.

#### Scenario: Listing project records

- **WHEN** a query reads projects, repositories, or execution records for a project
- **THEN** the platform returns only records belonging to that project

### Requirement: Safe project removal

The platform SHALL require an authorized decision before removing a project and SHALL NOT remove a project that owns active execution records.

#### Scenario: Removing a project with active executions

- **WHEN** an administrator requests removal of a project with active executions
- **THEN** the platform rejects the removal and reports the active executions
