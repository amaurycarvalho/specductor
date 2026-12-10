# ADR-0003: Git Branch and Pull Request Lifecycle

- Status: Accepted
- Date: 2026-12-10
- Source: `openspec/changes/add-git-branch-pr-lifecycle-skill/`
- Related: `.agents/skills/git-branch-pr-lifecycle/SKILL.md`, `CONTRIBUTING.md`, `openspec/specs/repository-governance/spec.md`, `openspec/specs/engineering-standards/spec.md`

## Context

The repository integrates pull requests exclusively with Squash and merge. A
squash merge creates a new commit on `main`; the original feature-branch commits
are not necessarily ancestors of that commit even when their changes have been
incorporated. Developers and AI coding agents that continue work from an
already-merged or stale branch, or that synchronize with unconditional force
pushes, produce duplicated commits, stale ancestry, conflicts, and divergent
local history.

`openspec/specs/repository-governance` already fixes the linear-history,
pull-request-only, required-CI, and squash-only rules. `CONTRIBUTING.md`
documents the contribution workflow. What was missing was a reusable,
agent-neutral description of the branch and pull-request lifecycle that the
Squash and Merge strategy requires, formal policy for sharing it across Codex
and OpenCode, and an explicit obligation for agents to use it.

## Decision

### Squash and Merge is the only integration strategy

The repository keeps Squash and merge as its sole pull-request integration
method. The resulting `main` history is linear, and an integrated pull request is
represented by a single squash commit whose message is the Conventional Commits
pull-request title.

### Branch creation and synchronization

Working branches are created from the latest `origin/main` after local `main` is
synchronized. Each branch and pull request carries one independent OpenSpec
change or one coherent development task. New work never starts from an obsolete
feature branch or from a branch whose changes were already incorporated through
Squash and Merge.

A branch is synchronized with `origin/main` by rebase when necessary rather than
by merge commits. Published history rewrites use `--force-with-lease`; the
repository does not permit unconditional force pushes.

### Post-merge lifecycle and parallel pull requests

After a pull request is integrated, local `main` is fast-forwarded to
`origin/main`, the integrated local branch is removed when safe, and the next
branch is created from the updated `main`. Commits already incorporated by
Squash and Merge are never replayed.

A merge can make other open pull requests outdated. Each open pull request is
inspected first, and only branches that actually need synchronization are
rebased, and only when the operation is safe. There is no blanket rebase of
every open pull request.

### One shared Skill for Codex and OpenCode

The reusable operational guidance lives in one portable Agent Skill at
`.agents/skills/git-branch-pr-lifecycle/SKILL.md`. Both Codex and OpenCode support
project-level Skills under `.agents/skills/`. OpenCode `1.19.4` discovery was
verified in this repository with `opencode debug skill`, which reported the Skill
at that location. Codex is not installed or on `PATH` in the implementation
environment, and the repository does not currently record a supported Codex
version, so Codex discovery remains **unverified**; compatibility is not assumed
from the convention alone, and no Codex-specific duplicate is introduced.

Platform-specific copies under `.codex/skills/`, `.opencode/skills/`, or similar
directories are not introduced. A platform-specific implementation is permitted
only after a concrete incompatibility is demonstrated and recorded. Existing
OpenSpec-generated `.opencode/skills/` copies are outside this decision and are
not a precedent for duplicating the shared Skill.

### Invocation policy

Agents must load and follow `git-branch-pr-lifecycle` when they create a working
branch, prepare or update a pull request, rebase or synchronize with
`origin/main`, diagnose divergence or duplicated commits, complete a merge and
start the next task, review other open pull requests, or recover a branch whose
changes were already squash-merged.

The Skill is not required for ordinary Git operations during implementation,
such as inspecting files, checking diffs, staging changes, or committing work,
unless one of the mandatory situations applies. An explicit user instruction
that deliberately requests a different workflow takes precedence; the agent must
explain any conflict with this policy rather than silently overriding it.

### Safety boundaries and authorization

Agents distinguish inspecting, recommending, and executing operations that
modify remote repository state. Without appropriate authorization they do not
discard uncommitted changes, use unconditional force pushes, delete remote
branches, rewrite branches with unknown ownership or concurrent work, merge pull
requests, change branch protection, or change the Squash and Merge policy.

### C4 Level 1 — System Context

```mermaid
flowchart TB
    developer([Developer])
    agent([AI Coding Agent<br/>Codex / OpenCode])
    maintainer([Maintainer])
    repo[SpecDuctor Repository]
    github[GitHub Remote]
    ci[CI Quality Gates]

    developer --> repo
    agent --> repo
    maintainer --> repo
    repo --> github
    repo --> ci
```

The developer and AI coding agent share one repository policy. GitHub hosts the
remote branch and pull-request state, and CI supplies the quality gates that must
pass before integration.

### C4 Level 2 — Containers

```mermaid
flowchart TB
    subgraph Repository[SpecDuctor Repository]
        skill[Shared Skill store<br/>.agents/skills/]
        worktree[Local worktree and Git CLI]
        policy[Policy documents<br/>CONTRIBUTING.md, ADR, specs]
    end
    subgraph Remote[GitHub]
        pullrequest[Pull request]
        main[main branch]
    end
    ci[CI Quality Gates]

    worktree --> pullrequest
    pullrequest --> main
    skill --> worktree
    policy --> skill
    policy --> worktree
    worktree --> ci
    ci --> pullrequest
```

- **Shared Skill store:** the single portable Skill that carries operational
  lifecycle instructions.
- **Local worktree and Git CLI:** where branches are created, rebased, and
  synchronized inside the issue's dedicated worktree.
- **Policy documents:** `CONTRIBUTING.md`, this ADR, and the normative
  specifications that establish the obligation and durable rules.
- **Pull request and `main` branch:** the integration boundary on GitHub.
- **CI quality gates:** the checks required before integration.

### C4 Level 3 — Components

- **`git-branch-pr-lifecycle` Skill:** the operational source for branch,
  pull-request, synchronization, post-merge, and safety instructions.
- **`CONTRIBUTING.md`:** the repository-level obligation to use the Skill.
- **ADR-0003:** this durable architectural and governance decision.
- **`repository-governance` and `engineering-standards` specifications:** the
  normative requirements for the lifecycle behavior and shared-Skill maintenance.

Level 3 is referenced here rather than expanded into code-level detail; level 4
structure is out of scope for this ADR.

## Consequences

### Positive

- Agents receive one consistent lifecycle procedure instead of re-deriving it
  from contribution prose.
- Branches created from current `origin/main`, safe published-branch updates, and
  post-merge cleanup reduce duplicated commits and stale ancestry.
- One shared Skill avoids the divergence already visible between duplicated
  OpenSpec Skills in `.agents/skills/` and `.opencode/skills/`.
- The policy is traceable across the ADR, normative specifications, and
  `CONTRIBUTING.md` without duplicating operational steps.

### Negative / Trade-offs

- Agents must recognize when a lifecycle situation applies; the Skill cannot
  enforce its own invocation.
- Codex discovery remains unverified until the supported version is exercised;
  a documented compatibility measure may be required.
- The repository carries an additional ADR, Skill, and contribution subsection
  to maintain, and the policy layers can drift if a future change updates only
  one of them.
- Squash and Merge means integrated feature branches are never safely reusable,
  so authors must create a new branch for each task.

### Operational implications

- Post-merge steps stop at Git branch and pull-request state; specification
  synchronization remains owned by the repository's post-merge specification
  flow.
- The one-worktree-per-issue rule remains in force; the Skill complements it.
- Automated enforcement of contribution rules remains owned by
  `add-contribution-workflow-enforcement`; this ADR and the Skill do not grant
  enforcement or authorization authority.

### Follow-ups

- Verify Codex discovery with the repository's supported version and record the
  observed result in this ADR.
- Keep `CONTRIBUTING.md`, this ADR, and the Skill consistent whenever the
  lifecycle policy changes.
