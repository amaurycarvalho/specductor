# Spec Delta

## Purpose

Defines automated enforcement of SpecDuctor repository governance and contribution rules.

## ADDED Requirements

### Requirement: Changelog and version checks

The project SHALL verify that releases maintain a Keep a Changelog entry and use Semantic Versioning, including a major version for incompatible changes.

#### Scenario: Release without changelog entry

- **WHEN** a release is prepared without a changelog entry for its version
- **THEN** the release validation fails

### Requirement: Conventional Commits enforcement

The project SHALL reject commits and pull-request titles that do not follow Conventional Commits.

#### Scenario: Invalid pull-request title

- **WHEN** a pull request has a title that is not a valid Conventional Commit
- **THEN** the required check fails and the pull request cannot merge

### Requirement: One worktree per issue

The project SHALL document and validate the one-worktree-per-issue workflow and SHALL NOT reuse a worktree for work on a different issue.

#### Scenario: Preparing issue work

- **WHEN** a developer starts work on an issue
- **THEN** the workflow requires a dedicated worktree before changes are made

### Requirement: Protected main

The project SHALL protect `main` with linear history, no direct pushes, and required pull request and CI checks.

#### Scenario: Pushing directly to main

- **WHEN** a contributor attempts to push directly to `main`
- **THEN** the protected branch rejects the push

#### Scenario: Merge commit

- **WHEN** a merge would create a merge commit
- **THEN** the branch protection rejects it to keep history linear

### Requirement: Squash-only merge from pull-request title

The project SHALL allow only squash merges and SHALL use the Conventional Commits pull-request title as the squash commit message.

#### Scenario: Squash merging

- **WHEN** a pull request is merged into `main`
- **THEN** the repository performs a squash merge whose message matches the pull-request title

### Requirement: Trailer policy

The project SHALL permit `Co-authored-by:` trailers only for humans and SHALL require `Assisted-by:` trailers for tools or agents that assisted.

#### Scenario: Crediting an agent

- **WHEN** a commit credits a tool or agent
- **THEN** validation requires an `Assisted-by:` trailer and rejects a tool or agent in `Co-authored-by:`

### Requirement: Automated enforcement

The project SHALL implement these rules as repository settings and required automated checks rather than relying on documentation alone.

#### Scenario: Bypassing checks

- **WHEN** a pull request does not satisfy the required checks
- **THEN** the protected branch prevents the merge
