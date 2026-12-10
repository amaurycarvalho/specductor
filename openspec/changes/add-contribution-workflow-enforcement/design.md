# Design

## Context

`CONTRIBUTING.md` and the foundation's `repository-governance` delta define the rules; this change enforces them. Some rules are server-side settings, some are required CI checks, and one (one worktree per issue) is primarily a local workflow because a server cannot observe worktrees reliably.

This change is the primary owner of contribution policies, engineering workflow enforcement, review requirements, and quality gates. It reinforces the project-wide engineering principles defined in `openspec/specs/engineering-standards` and must stay consistent with the architecture and lifecycle rules owned by the other changes.

## Goals / Non-Goals

**Goals:**

- Enforce commit, title, changelog, version, merge, trailer, and specification-workflow rules.
- Protect `main` with linear history and required checks.
- Preserve specification-driven changes and traceability between specifications and implementation.
- Keep enforcement visible and debuggable.
- Acknowledge where enforcement is advisory.

**Non-Goals:**

- Change the governance rules themselves.
- Add platform runtime behavior.
- Exercise control over a developer's local machine beyond documented workflow and optional local hooks.
- Grant any contribution check authority over platform lifecycle or authorization.

## Decisions

### 1. Split enforcement by layer

| Rule | Enforcement |
| --- | --- |
| Changelog entry, SemVer | CI check on release preparation and version tooling |
| Conventional Commits (commits) | CI commit-lint on the pull request |
| Conventional Commits (PR title) | Required CI title check plus squash-only merge using the title |
| One worktree per issue | Documented workflow plus an optional local pre-commit or script check; not server-enforceable |
| Linear history | Branch protection: require linear history, disallow merge commits |
| No direct pushes, required PR | Branch protection |
| Required CI | Branch protection required status checks |
| Squash-only | Repository merge settings |
| Squash message from title | Squash-only setting with PR title as commit message |
| Trailer policy | CI check on commit trailers |
| Specification-driven change | CI check for a change proposal and spec deltas before implementation |
| English documentation | Documentation lint or review check |
| Unmerged deltas stay out of main specs | CI check that `openspec/specs/` is unchanged for unmerged behavior |

### 2. Branch protection is configuration, not code

Repository settings are applied through the GitHub integration or an infrastructure-as-code step and verified by a check that reads the settings. This lets the change test that protection is active rather than assuming it.

### 3. Checks fail closed

Required checks report failure when validation cannot run, so a misconfigured pipeline cannot let a non-conforming pull request merge.

### 4. Worktree rule stays honest

The one-worktree-per-issue rule is documented and supported by an optional local check that compares the worktree path to the issue. It is not claimed as server-enforced; the design records this limitation rather than inventing unreliable enforcement.

### 5. Trailer classification

Trailer validation distinguishes humans from tools/agents by a maintained allowlist of known agent identities. `Assisted-by:` is required for listed tools/agents, and `Co-authored-by:` is rejected for them.

### 6. Contribution workflow reinforces engineering principles

Contribution enforcement preserves specification-driven changes, traceability between specifications and implementation, required validation and quality gates, English documentation, review and approval expectations, CI enforcement, and reproducible development workflows. These principles align with `openspec/specs/engineering-standards` and are enforced rather than documented only.

### 7. Contribution checks do not grant authority

A passing check, label, title, or merge does not authorize a specification phase transition, an execution, or a delivery decision. Those remain Control Plane decisions owned by `add-control-plane-orchestration`, `add-github-governance-integration`, and `add-spec-synchronization`. Contribution enforcement only validates repository conformance.

### 8. Consistency with architecture and lifecycle rules

Contribution policies reference the owning changes instead of restating their rules: specification authority and phase transitions (`add-spec-synchronization`), post-merge synchronization (`add-spec-synchronization`), execution and approval authority and the platform messaging contract (`add-control-plane-orchestration`), GitHub as evidence only (`add-github-governance-integration`), and deployment and release constraints (`add-local-compose-deployment`, `add-ci-release-distribution`). A contribution check must not create a rule that conflicts with those boundaries.

A change to a platform message schema or messaging contract is a behavior change and therefore follows the same specification-driven contribution rule: it carries its specification delta and versioning rationale. Contribution checks validate that such artifacts exist; they do not decide message compatibility or broker behavior, which remain owned by `add-control-plane-orchestration`.

## Failure behavior

- A non-conforming commit, title, changelog, version, trailer, or missing specification artifact fails its check with a message pointing to `CONTRIBUTING.md`.
- A branch-protection verification failure is treated as a configuration incident and blocks releases until corrected.
- If a check cannot determine an agent identity, it asks for an explicit `Assisted-by:` trailer rather than blocking indefinitely.

## Risks / Trade-offs

- [Overly strict commit lint blocks urgent fixes] → Document clear Conventional Commits examples and allow revert and chore types.
- [Local worktree rule unenforced] → Document honestly and provide an optional check.
- [Settings drift] → Verify branch protection in CI.
- [Agent allowlist staleness] → Keep the list small and reviewable.
- [Contribution checks mistaken for authority] → State explicitly that checks validate conformance only.

## Migration Plan

1. Add CI checks for commits, titles, changelog, versions, trailers, specification artifacts, documentation language, and unmerged deltas.
2. Enable branch protection and squash-only merging.
3. Add branch-protection verification.
4. Publish the optional local worktree check.
5. Verify the checks do not conflict with the architecture and lifecycle rules of the other changes.
