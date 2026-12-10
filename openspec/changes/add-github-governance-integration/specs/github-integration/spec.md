# Spec Delta

## Purpose

Defines the initial GitHub integration that links issues and pull requests to platform records without making Git state authoritative.

## ADDED Requirements

### Requirement: Linked external references

The platform SHALL link GitHub issues and pull requests to project, repository, specification, and execution records as external references.

#### Scenario: Linking a pull request

- **WHEN** a pull request is associated with a project execution
- **THEN** the platform records the pull-request reference on the execution record

### Requirement: Git state is not authoritative

The platform SHALL treat issue and pull-request state, labels, and checks as evidence rather than as substitutes for specification or platform lifecycle states.

#### Scenario: Label without governed status

- **WHEN** a pull request carries a status label but no governed specification state
- **THEN** the platform does not treat the label as proof of specification-driven execution

### Requirement: Minimum scopes

The integration SHALL request only the GitHub App or token scopes documented as necessary, each with a recorded purpose.

#### Scenario: Requesting access

- **WHEN** the integration authenticates to GitHub for a project
- **THEN** it requests only the documented minimum scopes for that project's repository

### Requirement: Governed status reporting

The platform SHALL report governed status to GitHub without allowing GitHub to change platform lifecycle state.

#### Scenario: Reporting status

- **WHEN** an execution reaches a governed state
- **THEN** the platform may report it to GitHub, and a later GitHub change does not alter the platform's recorded state

### Requirement: Project-scoped credentials

The integration SHALL use project-scoped, short-lived credentials injected only into the authorized environment and SHALL never store token values in repository-managed configuration.

#### Scenario: Handling a token

- **WHEN** an execution needs to read or report GitHub state
- **THEN** the platform injects a project-scoped credential, records a non-secret reference, and redacts the value from logs

### Requirement: Idempotent reconciliation

The integration SHALL reconcile links and status idempotently and SHALL record reconciliation failures for retry.

#### Scenario: Repeating a reconciliation

- **WHEN** the integration reconciles the same pull-request reference twice
- **THEN** it produces the same links without duplicating records
