# Proposal

## Why

The repository integrates every pull request with Squash and merge. A squash merge creates a new commit on `main` whose parent is not the feature branch tip, so the original branch commits are not ancestors of the integrated result even though their changes are present. AI coding agents that keep working from stale branches, reuse already-merged branches, or rebase with unconditional force pushes produce duplicated commits, stale ancestry, conflicts, and divergent local history. The repository has no reusable, agent-neutral guidance that encodes the branch and pull-request lifecycle that this integration strategy requires.

## What Changes

- Add a reusable Agent Skill, `git-branch-pr-lifecycle`, at `.agents/skills/git-branch-pr-lifecycle/SKILL.md`, shared by Codex and OpenCode.
- Define a mandatory invocation policy for branch creation, pull-request preparation and update, rebasing or synchronizing with `origin/main`, diagnosing divergence and duplicated commits, post-merge completion, and reviewing parallel open pull requests.
- Record the branch creation, published-branch synchronization, Squash and Merge, post-merge lifecycle, parallel pull-request, and safety-boundary rules the Skill must encode.
- Add an architecture decision record documenting the Squash and Merge integration policy, the shared-Skill decision, compatibility rationale, invocation policy, and safety boundaries.
- Update `CONTRIBUTING.md` to require Codex and OpenCode agents to load the Skill whenever its invocation policy applies, and to state that the Skill is shared and must not be duplicated or allowed to diverge across platforms.

This change introduces three distinct deliverables that must not be conflated: the reusable operational Skill, the formal repository policy (ADR plus normative requirements), and the documentation obligation in `CONTRIBUTING.md`. The Skill is the operational source of detailed instructions; the ADR and specifications define durable policy; `CONTRIBUTING.md` establishes the repository-level obligation to use the Skill.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `repository-governance`: Add requirements for the Git branch and pull-request lifecycle that Squash and Merge requires, including branch creation from current `origin/main`, safe synchronization of published branches, post-merge branch cleanup and parallel pull-request review, and mandatory agent use of the shared `git-branch-pr-lifecycle` Skill.
- `engineering-standards`: Add a requirement that Skills shared across agent platforms are maintained as one portable copy under `.agents/skills/` and are not duplicated or allowed to diverge across platform-specific directories without a demonstrated incompatibility.

## Impact

This change affects agent guidance and repository governance documentation only. It adds one Skill, one ADR, `CONTRIBUTING.md` guidance, and normative specification deltas. It does not add scripts, CI pipelines, hooks, branch-protection changes, or application code. Enforcement of the underlying contribution rules remains owned by `add-contribution-workflow-enforcement`; this change defines the branch and pull-request lifecycle guidance those rules require and the obligation for agents to follow it.
