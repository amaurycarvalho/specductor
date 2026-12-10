# project-isolation Specification

## Purpose

Defines independent project ownership, repository relationships, and isolation boundaries within one SpecDuctor installation.

## Requirements

### Requirement: Independent project registration

The platform SHALL register each managed project as an independent ownership and governance boundary with project-scoped execution, SDD, tool, agent, permission, audit, and policy configuration.

#### Scenario: Registering two projects

- **WHEN** an authorized administrator registers two independent projects
- **THEN** the platform retains separate project records and configuration for each project

### Requirement: Project and repository relationship

The platform SHALL model a project as the owner of one or more repositories. The initial implementation MAY support a single-primary-repository profile, but SHALL preserve a model that can associate additional repositories with the same project.

#### Scenario: Initial single-repository project

- **WHEN** an administrator registers a project in the initial profile
- **THEN** the platform records one primary repository without representing the project and repository as the same entity

### Requirement: Distinct execution domain concepts

The platform SHALL model Project, Repository, Execution Request, Execution Session, Workspace, Specification, Git Issue, and Pull Request as distinct concepts with explicit relationships and ownership boundaries.

#### Scenario: One request creates a session

- **WHEN** an authorized Execution Request is accepted for a Project and Repository
- **THEN** the platform creates or links an Execution Session with scoped Workspace and Specification references without equating it to a Git Issue or Pull Request

### Requirement: Project-scoped execution isolation

The platform SHALL associate every execution session, workspace, Git branch, worktree, credential reference, log, artifact, and audit record with exactly one project and SHALL deny cross-project access by default.

#### Scenario: Starting a project execution

- **WHEN** an authorized execution starts for a project
- **THEN** its resources and records are scoped to that project and are unavailable to another project without an explicit authorized relationship

### Requirement: External client-project configuration

The platform SHALL obtain client-project repository and execution configuration through registered project records or project-scoped external configuration and SHALL NOT require client-specific source code, absolute paths, credentials, business rules, or specifications in the SpecDuctor repository.

#### Scenario: Using a registered project

- **WHEN** the platform prepares an execution for a registered project
- **THEN** it uses project-scoped configuration without making the project a product dependency

### Requirement: English documentation and safe examples

The platform SHALL maintain its documentation, specifications, configuration descriptions, and examples in English. Examples SHALL use fictitious independent projects and SHALL NOT contain client-specific assumptions, credentials, or machine-specific paths.

#### Scenario: Publishing a configuration example

- **WHEN** the project publishes an example for project registration or deployment
- **THEN** the example is in English and uses only fictitious identifiers and non-sensitive portable values
