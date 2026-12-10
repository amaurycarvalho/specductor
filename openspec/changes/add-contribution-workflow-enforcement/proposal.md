# Proposal

## Why

The foundation defines repository governance rules for changelog, semver, Conventional Commits, worktrees, branch protection, squash merges, and commit trailers, and CONTRIBUTING documents them. Documentation alone does not enforce them. This change turns those rules into repository settings and automated checks so history and versions stay consistent.

## What Changes

- Introduce the `contribution-workflow` capability.
- Enforce Keep a Changelog, Semantic Versioning, and Conventional Commits in CI.
- Configure protected `main` with linear history, required pull request and CI, and squash-only merges.
- Enforce squash messages from Conventional Commits pull-request titles.
- Enforce human-only `Co-authored-by:` and tool/agent `Assisted-by:` trailers.
- Support the one-worktree-per-issue workflow where it can be validated.

## Capabilities

### New Capabilities

- `contribution-workflow`: Enforces the repository governance and contribution rules as automated checks and repository settings.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for branch protection, CI checks, and contribution validation. It implements the rules in `openspec/specs/repository-governance` (foundation delta) and `CONTRIBUTING.md`.
