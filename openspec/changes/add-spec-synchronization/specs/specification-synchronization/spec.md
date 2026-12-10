# Spec Delta

## Purpose

Defines the specification-driven development lifecycle, framework replaceability, authorization and archival boundaries, traceability, and deterministic post-merge synchronization that keeps main specifications equal to behavior already merged into `main`.

## ADDED Requirements

### Requirement: Configurable specification framework

The platform SHALL keep the specification-driven development framework configurable and replaceable, and SHALL NOT make OpenSpec an immutable platform dependency.

#### Scenario: Selecting a specification framework

- **WHEN** a project selects an approved specification-framework integration
- **THEN** the platform uses that framework without redefining its execution and governance lifecycle around one framework

### Requirement: SDD lifecycle and platform mapping

The platform SHALL distinguish specification authoring and refinement, validation, implementation, verification, integration, and archival, and SHALL define how framework-specific phases relate to its execution and governance lifecycle.

#### Scenario: Initial OpenSpec lifecycle

- **WHEN** a project uses the initial OpenSpec integration
- **THEN** the platform records the `explore -> propose -> apply -> verify -> archive` phases as specification references and evidence linked to its own lifecycle

#### Scenario: Phase relationship

- **WHEN** a specification moves from apply to verify
- **THEN** the platform links the implementation to verification evidence rather than treating the framework phase as a platform authorization

### Requirement: Phase transitions require authorization

A GitHub label, pull-request state, or framework command SHALL NOT automatically authorize an SDD phase transition; the Control Plane SHALL enforce the relevant authorization and lifecycle rules.

#### Scenario: Label-triggered transition

- **WHEN** a GitHub label indicates a specification phase change
- **THEN** the Control Plane treats it as evidence and does not authorize the transition without its own evaluation

### Requirement: Asynchronous phase transitions preserve Control Plane authority

When SDD phase transitions are coordinated asynchronously, the platform SHALL process the related events idempotently and SHALL authorize the transition in the Control Plane before recording it, SHALL use the platform messaging contract owned by `add-control-plane-orchestration` without redefining it, and SHALL NOT treat the message broker as the authority for specification lifecycle, phase transitions, or archival.

#### Scenario: Duplicate or delayed phase event

- **WHEN** a phase-transition event is delivered more than once or out of order
- **THEN** the platform processes it idempotently and does not advance the specification phase without a Control Plane authorization decision

#### Scenario: Broker is not lifecycle authority

- **WHEN** a message indicates a specification phase change
- **THEN** the Control Plane validates it against persisted state and policy rather than treating the broker or message as the authority

### Requirement: Archival distinct from delivery completion

Specification archival SHALL be distinct from final delivery completion, and archival SHALL occur only after the required merge and verification conditions are satisfied.

#### Scenario: Archiving after integration

- **WHEN** a specification is archived after integration
- **THEN** the platform confirms the required merge and verification conditions before recording archival

#### Scenario: Archival is not completion

- **WHEN** a specification is archived
- **THEN** the platform does not automatically record final delivery completion

#### Scenario: Premature archival

- **WHEN** archival is requested without the required merge or verification evidence
- **THEN** the platform rejects the archival and records the decision

### Requirement: Delivery traceability

The platform SHALL preserve traceability between execution requests, specifications and changes, implementation commits, pull requests, verification results, integration outcomes, and archival evidence.

#### Scenario: Reviewing a delivery

- **WHEN** an auditor reviews a completed delivery
- **THEN** the platform links each execution request, specification, commit, pull request, verification result, integration outcome, and archival record as explicit references

### Requirement: Specs reflect merged behavior only

`openspec/specs/` SHALL contain exclusively behavior already merged into `main`; unmerged behavior SHALL remain only in change deltas.

#### Scenario: Unmerged change

- **WHEN** a change exists whose pull request is not merged into `main`
- **THEN** `openspec/specs/` does not include that change's delta behavior

### Requirement: Post-merge synchronization

The project SHALL synchronize accepted deltas into `openspec/specs/` only after the change's pull request is merged into `main`.

#### Scenario: Merged change

- **WHEN** a change is squash-merged into `main`
- **THEN** the post-merge flow synchronizes its deltas into `openspec/specs/`

#### Scenario: Pre-merge attempt

- **WHEN** synchronization is triggered before the pull request is merged
- **THEN** the flow does not modify `openspec/specs/`

### Requirement: Determinism

The synchronization SHALL produce the same `openspec/specs/` result for the same merged commit, independent of branch, machine, or run order.

#### Scenario: Repeating synchronization

- **WHEN** synchronization runs twice for the same merged commit
- **THEN** the second run produces no additional changes

### Requirement: Failure safety

A failed synchronization SHALL be reported and SHALL NOT leave `openspec/specs/` partially updated.

#### Scenario: Sync failure

- **WHEN** synchronization fails partway through
- **THEN** it reports the failure and leaves `openspec/specs/` consistent with the last successful state

### Requirement: Recovery

The project SHALL support re-running synchronization to recover from a reported failure without manual reconstruction.

#### Scenario: Recovering a failed sync

- **WHEN** an operator or automation re-runs synchronization after a reported failure
- **THEN** `openspec/specs/` converges to the state required by the merged commit
