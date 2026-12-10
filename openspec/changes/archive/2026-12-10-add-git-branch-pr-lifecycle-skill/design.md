# Design

## Context

See `proposal.md` for motivation. The repository already integrates only through Squash and merge (`openspec/specs/repository-governance`), keeps `openspec/specs/` synchronized only after merge (`openspec/specs/spec-driven-execution`), and requires reusable procedures to be captured as Skills (`openspec/specs/engineering-standards`). `CONTRIBUTING.md` documents branch, worktree, squash-merge, and quality-gate rules, but it does not tell AI agents how to keep branch history consistent across the full Lifecycle.

Repository inspection for this planning task found:

- Existing Agent Skills live under `.agents/skills/<name>/SKILL.md` and use YAML frontmatter with `name` and `description`; the OpenSpec-generated ones also carry `allowed-tools`, `license`, `compatibility`, and `metadata`.
- A second copy of each OpenSpec Skill exists under `.opencode/skills/`. The two copies have already diverged: the `.agents/skills/` copies contain Codex-oriented invocation text, while the `.opencode/skills/` copies contain OpenCode slash-command text. This is concrete evidence of the divergence risk this change addresses.
- OpenCode `1.19.4` is installed and available in this environment. The running agent discovered at least one Skill from `.agents/skills/`, which shows that this OpenCode version can read project Skills from that directory.
- Codex is not installed or on `PATH` in this environment, so Codex discovery cannot be verified during planning and must be verified during implementation against the repository's supported Codex version.
- `repository-governance` and `engineering-standards` are the owning capabilities for this behavior. `add-contribution-workflow-enforcement` owns automated enforcement of contribution rules and explicitly does not change governance rules, so this change is complementary and non-authoritative over enforcement.

## Goals / Non-Goals

**Goals:**

- Make one portable Skill the operational source of detailed branch and pull-request lifecycle instructions.
- Make the invocation policy discoverable from the Skill's frontmatter and explicit in repository documentation.
- Record the durable policy in an ADR and in normative requirements so the Skill cannot silently drift from the repository rules.
- Keep the change instruction-only: no scripts, hooks, CI jobs, branch-protection changes, or application code.

**Non-Goals:**

- Enforce the lifecycle automatically; that remains the contribution-workflow and branch-protection scope.
- Replace the existing worktree, squash-merge, or post-merge specification-synchronization rules.
- Refactor or remove the already-duplicated OpenSpec Skills under `.opencode/skills/`; this change must not create another divergent pair.
- Provide a generic Git automation framework or additional Skills.

## Decisions

### 1. One shared Skill at a portable project location

Create `.agents/skills/git-branch-pr-lifecycle/SKILL.md` as the single source. Both Codex and OpenCode support project-level Skills under `.agents/skills/`, and OpenCode `1.19.4` was observed reading a Skill from that directory in this repository. Do not create `.codex/skills/` or `.opencode/skills/git-branch-pr-lifecycle/` copies.

Alternative considered: platform-specific copies. Rejected because the existing OpenSpec Skills already show divergence between `.agents/skills/` and `.opencode/skills/`, and because duplication would require synchronization that no mechanism in this change provides.

If implementation verification proves that the repository's supported Codex version cannot discover this path, the fallback is a documented, minimal compatibility measure. It must be justified by the observed failure, recorded in the ADR and design, and must not silently create a second independently maintained copy.

### 2. Invocation policy is communicated at three layers

- **Metadata layer:** the Skill frontmatter `name` is `git-branch-pr-lifecycle`; the `description` names the mandatory situations (branch creation, pull-request preparation or update, rebase or `origin/main` synchronization, divergence and duplicated-commit diagnosis, post-merge completion, parallel pull-request review, and squash-merge recovery) so automatic discovery can match them.
- **Operational layer:** the Skill body encodes the branch-creation, pull-request preparation, published-branch synchronization, Squash and Merge, post-merge, parallel pull-request, and safety-boundary rules as instructions.
- **Policy layer:** ADR-0003 records the durable decision, `openspec/specs/repository-governance` and `openspec/specs/engineering-standards` record normative requirements, and `CONTRIBUTING.md` records the repository-level obligation to use the Skill.

The Skill remains the only place with detailed operational steps. The policy layers reference it instead of restating those steps.

### 3. ADR-0003 records the formal policy

Existing ADRs are numbered `0001` and `0002` under `docs/adrs/`, named `NNNN-kebab-title.md`, and each contains status, date, context, decision, C4 context, and consequences. The next identifier is **`docs/adrs/0003-git-branch-pr-lifecycle.md`**.

ADR-0003 covers the Squash and Merge divergence problem, the decision to keep Squash and merge as the only integration strategy, branch creation and synchronization policy, post-merge lifecycle, parallel pull requests, the one-shared-Skill decision and its location, mandatory and optional invocation, safety boundaries and authorization, and consequences and trade-offs. It also records the C4 levels 1-3 view that the engineering-standards ADR rule requires, mapped to this governance concern: the developer and AI agent as actors, the repository and GitHub as external systems, and the shared Skill, working tree, pull request, and `main` branch as the interacting containers and components.

Alternative considered: document the policy only in `CONTRIBUTING.md`. Rejected because a contribution guide is procedural, not an architecture decision record, and future changes need a stable rationale for the shared-Skill and Squash and Merge lifecycle decisions.

### 4. CONTRIBUTING.md establishes the obligation without duplicating the Skill

Add a focused subsection under the Developer section that identifies `git-branch-pr-lifecycle`, states its purpose, lists the mandatory invocation situations, links to ADR-0003 for the formal policy, and states that the Skill is shared by Codex and OpenCode and must not be independently duplicated or allowed to diverge. Keep the existing issue, worktree, branch-protection, commit, versioning, specification-driven, quality-gate, and pull-request checklist content intact.

Alternative considered: paste the full lifecycle rules into `CONTRIBUTING.md`. Rejected because it would create a second source of operational truth that can drift from the Skill.

### 5. Ownership and non-overlap

`add-contribution-workflow-enforcement` continues to own automated checks and repository settings for contribution rules. This change adds the lifecycle guidance those rules presume and the normative obligation for agents to follow it. It does not claim enforcement authority, does not modify the `contribution-workflow` delta, and does not change branch protection or merge settings.

The existing "One worktree per issue" rule stays in force; the Skill treats the working branch as living inside the issue's dedicated worktree rather than replacing that rule. Post-merge synchronization of `openspec/specs/` remains owned by `spec-driven-execution` and `add-spec-synchronization`; the Skill's post-merge steps stop at Git branch and pull-request state and defer specification synchronization to that flow.

## Risks / Trade-offs

- **Codex discovery is unverified in this environment** -> Verify during implementation with the supported Codex version and document the result or limitation in ADR-0003; do not assume compatibility from the convention alone.
- **Frontmatter description becomes too broad and triggers on ordinary Git work** -> Keep the description specific to lifecycle situations and state explicitly in the Skill that ordinary inspect, diff, stage, and commit operations do not require loading it.
- **Policy layers drift from the Skill** -> Reference the Skill from the ADR and `CONTRIBUTING.md`, and add a consistency validation task instead of copying operational steps.
- **Operators read the Skill as authorization to force-push or delete branches** -> Encode the safety boundaries and require explicit authorization before remote-state mutation; use `--force-with-lease` only.
- **Existing `.opencode/skills/` duplication is mistaken for the new pattern** -> State in the ADR and `CONTRIBUTING.md` that the shared Skill must not be duplicated; do not add a new pair, and leave cleanup of unrelated OpenSpec-generated copies out of scope.

## Migration Plan

1. Write the Skill at `.agents/skills/git-branch-pr-lifecycle/SKILL.md` with frontmatter and lifecycle instructions.
2. Write ADR-0003.
3. Update `CONTRIBUTING.md` with the obligation and references.
4. Verify Skill structure, OpenCode discovery, and Codex discovery on the supported version.
5. Verify consistency across the Skill, ADR, `CONTRIBUTING.md`, and the spec deltas.
6. Run `openspec validate add-git-branch-pr-lifecycle-skill --strict` and `make quality-gate`.

Rollback is deletion of the Skill, ADR, and `CONTRIBUTING.md` subsection plus this change; no runtime state or repository settings are modified.

## Open Questions

- Which Codex version the repository supports, and whether that version discovers project Skills under `.agents/skills/`. This must be answered during implementation; it can change the compatibility note but not the one-shared-Skill decision unless it fails.
