# repository-governance Specification

## Purpose

Defines how SpecDuctor governs its own repository, releases, and contributions so that history, versions, and specifications remain consistent and auditable.

## Requirements

### Requirement: Changelog maintenance

The project SHALL maintain a changelog following the Keep a Changelog convention and SHALL document user-visible changes for each released version.

#### Scenario: Publishing a release

- **WHEN** a new release is published
- **THEN** the changelog contains an entry for that version describing the released changes

### Requirement: Semantic versioning

The project SHALL assign release versions using Semantic Versioning and SHALL identify incompatible changes through the major version.

#### Scenario: Releasing a breaking change

- **WHEN** a release introduces an incompatible behavior change
- **THEN** its version increments the major version according to Semantic Versioning

### Requirement: Conventional Commits

All commits and pull-request titles SHALL follow the Conventional Commits convention.

#### Scenario: Opening a pull request

- **WHEN** an author opens or updates a pull request
- **THEN** the pull-request title uses a Conventional Commits type and description

### Requirement: One worktree per issue

The project SHALL conduct work for each issue in a dedicated Git worktree created for that issue and SHALL NOT reuse a worktree for work on a different issue.

#### Scenario: Starting issue work

- **WHEN** a developer starts implementing an issue
- **THEN** the developer creates a dedicated worktree for that issue before making changes

### Requirement: Linear main history

The main branch SHALL preserve a linear history and SHALL reject merge commits.

#### Scenario: Merging a pull request

- **WHEN** a pull request is merged into main
- **THEN** the resulting main history contains no merge commit

### Requirement: Pull request and CI required for main

The main branch SHALL reject direct pushes, SHALL require a pull request, and SHALL require successful configured CI before merge.

#### Scenario: Attempting a direct push

- **WHEN** a contributor attempts to push commits directly to main
- **THEN** the protected branch rejects the push

#### Scenario: Merging without CI

- **WHEN** a pull request has not passed the required CI checks
- **THEN** the protected branch prevents the merge

### Requirement: Squash-only merge

The main branch SHALL allow only squash merges.

#### Scenario: Selecting a merge method

- **WHEN** a contributor merges a pull request into main
- **THEN** the repository performs a squash merge and disables other merge methods

### Requirement: Squash message from pull request title

The squash merge SHALL use the pull-request title, conforming to Conventional Commits, as the squash commit message.

#### Scenario: Squashing a pull request

- **WHEN** a pull request is squash-merged into main
- **THEN** the resulting squash commit message matches the Conventional Commits pull-request title

### Requirement: Commit trailers

The project SHALL use `Co-authored-by:` trailers only for human coauthors and SHALL use `Assisted-by:` trailers to credit tools or agents that assisted the work.

#### Scenario: Crediting assistance

- **WHEN** a tool or agent assisted a change
- **THEN** the commit credits it with an `Assisted-by:` trailer rather than `Co-authored-by:`

#### Scenario: Crediting a human coauthor

- **WHEN** a human coauthored a change
- **THEN** the commit credits that person with a `Co-authored-by:` trailer
