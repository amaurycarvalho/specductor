# Design

## Context

`CONTRIBUTING.md` and the foundation's `repository-governance` delta define the rules; this change enforces them. Some rules are server-side settings, some are required CI checks, and one (one worktree per issue) is primarily a local workflow because a server cannot observe worktrees reliably.

## Goals / Non-Goals

**Goals:**

- Enforce commit, title, changelog, version, merge, and trailer rules.
- Protect `main` with linear history and required checks.
- Keep enforcement visible and debuggable.
- Acknowledge where enforcement is advisory.

**Non-Goals:**

- Change the governance rules themselves.
- Add platform runtime behavior.
- Exercise control over a developer's local machine beyond documented workflow and optional local hooks.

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

### 2. Branch protection is configuration, not code

Repository settings are applied through the GitHub integration or an infrastructure-as-code step and verified by a check that reads the settings. This lets the change test that protection is active rather than assuming it.

### 3. Checks fail closed

Required checks report failure when validation cannot run, so a misconfigured pipeline cannot let a non-conforming pull request merge.

### 4. Worktree rule stays honest

The one-worktree-per-issue rule is documented and supported by an optional local check that compares the worktree path to the issue. It is not claimed as server-enforced; the design records this limitation rather than inventing unreliable enforcement.

### 5. Trailer classification

Trailer validation distinguishes humans from tools/agents by a maintained allowlist of known agent identities. `Assisted-by:` is required for listed tools/agents, and `Co-authored-by:` is rejected for them.

## Failure behavior

- A non-conforming commit, title, changelog, version, or trailer fails its check with a message pointing to `CONTRIBUTING.md`.
- A branch-protection verification failure is treated as a configuration incident and blocks releases until corrected.
- If a check cannot determine an agent identity, it asks for an explicit `Assisted-by:` trailer rather than blocking indefinitely.

## Risks / Trade-offs

- [Overly strict commit lint blocks urgent fixes] → Document clear Conventional Commits examples and allow revert and chore types.
- [Local worktree rule unenforced] → Document honestly and provide an optional check.
- [Settings drift] → Verify branch protection in CI.
- [Agent allowlist staleness] → Keep the list small and reviewable.

## Migration Plan

1. Add CI checks for commits, titles, changelog, versions, and trailers.
2. Enable branch protection and squash-only merging.
3. Add branch-protection verification.
4. Publish the optional local worktree check.
