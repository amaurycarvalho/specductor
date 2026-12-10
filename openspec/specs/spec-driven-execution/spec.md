# spec-driven-execution Specification

## Purpose

Defines specification-driven delivery and the governed execution contract for project work in SpecDuctor.

## Requirements

### Requirement: Authoritative specification lifecycle

The platform SHALL orchestrate project execution through structured specifications and their validated lifecycle, covering specification management, planning, task decomposition, implementation, validation, review, integration, delivery, and traceability.

#### Scenario: Initiating specification-driven work

- **WHEN** an execution request is accepted for a project
- **THEN** the platform records and evaluates the applicable specification lifecycle state before implementation work begins

### Requirement: Lifecycle state separation

The platform SHALL maintain distinct project governance, specification lifecycle, agent execution, Git integration, and delivery states, with explicit relationships rather than inferred equivalence.

#### Scenario: Pull request without validated specification

- **WHEN** a pull request exists without a validated project specification state
- **THEN** the platform does not treat the pull request or its labels as proof that specification-driven execution is valid

### Requirement: Control Plane ownership

The SpecDuctor Control Plane SHALL own persistent platform state, project governance, authorization decisions, and execution records. An agent orchestrator, including Hermes Agent in an initial profile, SHALL be an integration and SHALL NOT be the authoritative owner of that state.

#### Scenario: Orchestrator reports a result

- **WHEN** an orchestration integration reports an execution result
- **THEN** the Control Plane records and evaluates the report against the authorized execution and lifecycle state

### Requirement: Governed execution contract

The platform SHALL associate each delegated execution with an execution identity; project and repository context; authorized capabilities; input and output references; timeout; cancellation semantics; status reporting; evidence and audit references; and failure and recovery semantics.

#### Scenario: Cancelling an execution

- **WHEN** an authorized actor cancels an active execution
- **THEN** the execution contract records the cancellation request, reports a terminal or recoverable outcome, and preserves relevant evidence references

### Requirement: Framework-neutral specification integration

The platform SHALL support integration with specification frameworks through explicit boundaries and SHALL NOT make OpenSpec or SpecKit an immutable platform dependency.

#### Scenario: Selecting a specification framework integration

- **WHEN** a project is configured to use an approved specification framework integration
- **THEN** the platform uses the project's integration profile without redefining the platform's core execution lifecycle around one framework

### Requirement: Replaceable execution integrations

The platform SHALL define integration boundaries for agent orchestrators, coding agents, LLM providers, version-control providers, CI/CD systems, and execution environments where replacement is an architectural requirement.

#### Scenario: Changing a coding-agent integration

- **WHEN** a project selects an approved alternative coding-agent integration
- **THEN** the project retains its specification, governance, audit, and delivery lifecycle records independent of the previous coding agent

### Requirement: Post-merge specification synchronization

The platform SHALL keep change behavior in change deltas until the change is merged into main and SHALL synchronize approved deltas into `openspec/specs/` only through a deterministic post-merge flow. `openspec/specs/` SHALL contain exclusively behavior already merged into main.

#### Scenario: Change not yet merged

- **WHEN** a change exists but its pull request is not merged into main
- **THEN** `openspec/specs/` does not include that change's delta behavior

#### Scenario: Change merged into main

- **WHEN** a change is squash-merged into main
- **THEN** the post-merge flow deterministically synchronizes its deltas into `openspec/specs/` so that main specifications reflect only merged behavior
