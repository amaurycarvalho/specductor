# Spec Delta

## Purpose

Defines deterministic post-merge synchronization that keeps main specifications equal to behavior already merged into `main`.

## ADDED Requirements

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
