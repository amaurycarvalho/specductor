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

### Requirement: Mandatory Git lifecycle Skill invocation

Coding agents SHALL load and follow the `git-branch-pr-lifecycle` Skill before performing a branch or pull-request lifecycle operation that the Skill covers.

#### Scenario: Creating a working branch

- **WHEN** an agent creates a working branch for an OpenSpec change or an independent development task
- **THEN** the agent loads and follows `git-branch-pr-lifecycle` before creating the branch

#### Scenario: Preparing or updating a pull request

- **WHEN** an agent prepares a branch for pull-request creation or updates an existing pull request
- **THEN** the agent loads and follows `git-branch-pr-lifecycle` before preparing or updating the pull request

#### Scenario: Synchronizing with origin/main

- **WHEN** an agent rebases or otherwise synchronizes a working branch with `origin/main`
- **THEN** the agent loads and follows `git-branch-pr-lifecycle` before synchronizing the branch

#### Scenario: Diagnosing branch history

- **WHEN** an agent diagnoses branch divergence, duplicated commits, stale ancestry, or Squash and Merge conflicts
- **THEN** the agent loads and follows `git-branch-pr-lifecycle` before recommending or applying a remedy

#### Scenario: Completing a merge

- **WHEN** a pull request has been merged and an agent prepares the next development task
- **THEN** the agent loads and follows `git-branch-pr-lifecycle` before starting the next task

#### Scenario: Reviewing parallel pull requests

- **WHEN** an agent reviews the impact of a merged pull request on other open pull requests
- **THEN** the agent loads and follows `git-branch-pr-lifecycle` before rebasing or recommending rebase of those pull requests

#### Scenario: Recovering from squash-merged commits

- **WHEN** a branch contains commits whose changes were already incorporated into `main` through Squash and Merge
- **THEN** the agent loads and follows `git-branch-pr-lifecycle` before attempting recovery

### Requirement: Ordinary Git operations without mandatory Skill invocation

Agents SHALL NOT require loading `git-branch-pr-lifecycle` for ordinary Git operations that are not a mandatory invocation situation.

#### Scenario: Inspecting or committing work

- **WHEN** an agent inspects files, checks a diff, stages changes, or commits work during implementation
- **THEN** the agent is not required to load `git-branch-pr-lifecycle` unless another mandatory invocation situation applies

### Requirement: User instruction precedence

An explicit user instruction that deliberately requests a different Git workflow SHALL take precedence over automatic Skill invocation, and the agent SHALL identify any conflict with repository policy and explain its implications.

#### Scenario: User requests a conflicting workflow

- **WHEN** a user deliberately instructs a workflow that conflicts with `git-branch-pr-lifecycle`
- **THEN** the agent explains the conflict and its implications instead of silently overriding either the user or the repository policy

### Requirement: Branch creation from current origin/main

Before creating a working branch, an agent SHALL fetch remote references, synchronize local `main` with `origin/main`, and create the branch from the latest `origin/main`.

#### Scenario: Creating a new branch

- **WHEN** an agent creates a working branch
- **THEN** the branch starts from the current `origin/main` after local `main` is synchronized

### Requirement: One task per branch and pull request

Each branch and pull request SHALL contain one independent OpenSpec change or one coherent development task and SHALL NOT be based on an obsolete feature branch or a branch already incorporated through Squash and Merge.

#### Scenario: Starting a new change

- **WHEN** an agent starts a new OpenSpec change or coherent development task
- **THEN** it creates a separate branch from `origin/main` rather than extending an already-merged or obsolete feature branch

### Requirement: Pull-request preparation

Before a branch is considered ready for integration, an agent SHALL verify that the branch contains only the intended changes, synchronize it with `origin/main` by rebase when necessary without adding merge commits, run the applicable quality gates and OpenSpec validations, and confirm that the resulting diff does not reintroduce changes already integrated into `main`.

#### Scenario: Preparing a pull request

- **WHEN** an agent prepares or updates a pull request
- **THEN** the branch is rebased on current `origin/main` when necessary, quality gates and OpenSpec validations pass, and the diff contains only the intended changes

### Requirement: Safe synchronization of published branches

When rewriting a published branch, an agent SHALL confirm that the working tree is clean or preserved, inspect for concurrent updates, rebase against the latest `origin/main`, and update the remote with `git push --force-with-lease` rather than unconditional force.

#### Scenario: Rebasing a published branch

- **WHEN** a published branch requires a history rewrite to synchronize with `origin/main`
- **THEN** the agent uses `git push --force-with-lease` after confirming the working tree state and checking for concurrent work

#### Scenario: Uncertain branch ownership

- **WHEN** a rewrite could overwrite concurrent work or branch ownership is unclear
- **THEN** the agent stops and requests guidance instead of rewriting the branch

### Requirement: Squash and Merge branch lifecycle

After a pull request is squash-merged, an agent SHALL treat the original feature-branch commits as not necessarily ancestral to `main`, synchronize local `main` with `origin/main`, delete the integrated local branch when safe, and create the next branch from updated `main` without replaying incorporated commits.

#### Scenario: Completing an integrated pull request

- **WHEN** a pull request is squash-merged into `main`
- **THEN** the agent fast-forwards local `main`, removes the integrated local feature branch when safe, and bases subsequent work on the updated `main`

#### Scenario: Reusing a squash-merged branch

- **WHEN** an agent considers reusing a feature branch whose changes are already on `main`
- **THEN** the agent does not assume the branch is safely reusable and does not replay commits already incorporated through Squash and Merge

### Requirement: Post-merge synchronization sequence

After each merge, an agent SHALL fetch remote references, update local `main` with fast-forward-only synchronization, verify the integrated branch status, remove the local feature branch when safe, and inspect other open pull requests.

#### Scenario: Running post-merge steps

- **WHEN** a pull request merge completes
- **THEN** the agent performs the post-merge fetch, fast-forward update, branch-status verification, safe local branch removal, and review of other open pull requests

### Requirement: Conditional rebase of parallel pull requests

An agent SHALL determine whether an open pull request actually needs synchronization before rebasing it, SHALL rebase affected branches only when necessary and safe, and SHALL use `--force-with-lease` for published branch updates.

#### Scenario: Reviewing open pull requests after a merge

- **WHEN** a merge makes other open pull requests outdated relative to `main`
- **THEN** the agent identifies the affected branches, rebases only those that need it when safe, and uses `--force-with-lease` for published updates

#### Scenario: Avoiding unnecessary rebase

- **WHEN** an open pull request does not need synchronization
- **THEN** the agent leaves it unchanged

### Requirement: Repository-state safety boundaries

Agents SHALL distinguish inspecting, recommending, and executing operations that modify remote repository state and SHALL NOT perform unauthorized or destructive repository operations.

#### Scenario: Destructive or unauthorized operation

- **WHEN** an operation would discard uncommitted user changes, use unconditional force, delete remote branches, rewrite unknown-ownership branches, merge pull requests, or change branch protection or the Squash and Merge policy
- **THEN** the agent does not execute it without appropriate authorization

#### Scenario: Recommending versus executing

- **WHEN** an agent inspects or recommends a repository-state change
- **THEN** the agent does not execute the change without authorization
