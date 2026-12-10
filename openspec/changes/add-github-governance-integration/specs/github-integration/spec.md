# Spec Delta

## Purpose

Defines the initial GitHub integration that links issues and pull requests to platform records without making GitHub state authoritative, and defines GitHub content as untrusted input.

## ADDED Requirements

### Requirement: Linked external references

The platform SHALL link GitHub issues and pull requests to project, repository, specification, and execution records as external references.

#### Scenario: Linking a pull request

- **WHEN** a pull request is associated with a project execution
- **THEN** the platform records the pull-request reference on the execution record

### Requirement: GitHub governance boundaries

The platform SHALL treat GitHub Issues as tracking, visibility, and governance references, labels as high-level lifecycle indicators, comments as progress and decision communication, and Pull Requests as code review and integration workflows, while repository specifications remain the authoritative technical source.

#### Scenario: Using a specification as authority

- **WHEN** a GitHub issue or pull request describes behavior that differs from the repository specification
- **THEN** the platform treats the specification as authoritative and the GitHub content as a reference

### Requirement: Git state is not authoritative

The platform SHALL treat issue and pull-request state, labels, and checks as evidence rather than as substitutes for specification or platform lifecycle states.

#### Scenario: Label without governed status

- **WHEN** a pull request carries a status label but no governed specification state
- **THEN** the platform does not treat the label as proof of specification-driven execution

### Requirement: GitHub events cannot bypass authorization

GitHub events and content SHALL NOT bypass Control Plane authorization and policy enforcement, and an event SHALL NOT authorize a platform transition.

#### Scenario: Event requests a transition

- **WHEN** a GitHub event indicates a state that the Control Plane has not authorized
- **THEN** the Control Plane records the event as evidence and does not advance its own lifecycle

### Requirement: GitHub content is untrusted input

The platform SHALL treat issue bodies, pull-request descriptions, comments, labels, and other GitHub content as untrusted input, including protection against prompt injection and attempts to influence permissions, credentials, or execution policies.

#### Scenario: Prompt injection in a comment

- **WHEN** a GitHub comment instructs the platform or agent to expand privileges or change policy
- **THEN** the platform does not expand authorization and records the attempt

#### Scenario: Authenticated event with untrusted content

- **WHEN** a webhook or event is authenticated as originating from GitHub
- **THEN** the platform still treats its content as untrusted for authorization purposes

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

### Requirement: Completion requires Control Plane validation

The platform SHALL NOT report delivery complete because of a GitHub label, a merged pull request, or an agent claim alone; completion SHALL be a Control Plane decision based on validated lifecycle and evidence.

#### Scenario: Agent claims completion

- **WHEN** an agent or a GitHub state claims implementation is complete without Control Plane validation
- **THEN** the platform does not record final delivery completion

#### Scenario: Governed delivery relationship

- **WHEN** an execution reaches integration
- **THEN** the platform keeps execution lifecycle, pull-request creation, human approval, merge confirmation, specification archival, and final completion as distinct linked states

### Requirement: Idempotent reconciliation

The integration SHALL reconcile links and status idempotently and SHALL record reconciliation failures for retry.

#### Scenario: Repeating a reconciliation

- **WHEN** the integration reconciles the same pull-request reference twice
- **THEN** it produces the same links without duplicating records
