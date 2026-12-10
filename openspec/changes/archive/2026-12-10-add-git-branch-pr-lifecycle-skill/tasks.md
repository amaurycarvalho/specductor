# Tasks

## 1. Shared Skill

- [x] 1.1 Create `.agents/skills/git-branch-pr-lifecycle/SKILL.md` with YAML frontmatter declaring `name: git-branch-pr-lifecycle` and a concise `description` naming the mandatory lifecycle situations; verify the frontmatter parses as YAML and both fields are present.
- [x] 1.2 State the invocation policy in the Skill body: mandatory situations, ordinary Git operations that do not require loading, and explicit user-instruction precedence with policy-conflict disclosure; verify reading the Skill answers when to load it and when not to.
- [x] 1.3 Encode branch creation rules (fetch, synchronize local `main`, branch from latest `origin/main`, one change or task per branch, never base on obsolete or squash-merged branches); verify each rule appears as an actionable instruction.
- [x] 1.4 Encode pull-request preparation and published-branch synchronization rules (intended-changes check, rebase without merge commits, quality gates and OpenSpec validation, diff review, clean/preserved tree, concurrent-update inspection, `--force-with-lease`, stop when ownership is unclear); verify each rule appears as an actionable instruction.
- [x] 1.5 Encode Squash and Merge history behavior and post-merge lifecycle: a squash commit is not ancestral to the feature-branch commits, synchronize local `main`, remove the integrated local branch when safe, start the next branch from updated `main`, and never replay incorporated commits; verify the explanation and steps are present.
- [x] 1.6 Encode post-merge parallel pull-request review: fetch, fast-forward `main`, verify branch status, inspect open pull requests, identify outdated branches, rebase only when necessary and safe, and use `--force-with-lease`; verify the Skill forbids automatically rebasing every open pull request.
- [x] 1.7 Encode safety boundaries (no unauthorized discarding of changes, unconditional force pushes, remote-branch deletion, unknown-ownership rewrites, merges, branch-protection changes, or Squash and Merge policy changes) and the inspect/recommend/execute distinction; verify the prohibited actions are listed explicitly.
- [x] 1.8 Confirm the Skill is self-contained with no scripts, hooks, dependencies, or additional infrastructure, and that no `.codex/skills/` or `.opencode/skills/git-branch-pr-lifecycle/` copy exists; verify with a directory listing.

## 2. Architecture decision record

- [x] 2.1 Create `docs/adrs/0003-git-branch-pr-lifecycle.md` following the existing ADR format (status, date, context, decision, consequences) and confirm ADR-0001 and ADR-0002 remain unchanged.
- [x] 2.2 Document the Squash and Merge divergence problem, the decision to keep Squash and merge as the only integration strategy, branch creation and synchronization policy, post-merge lifecycle, and parallel open pull-request handling; verify each topic has a corresponding section.
- [x] 2.3 Record the one-shared-Skill decision, `.agents/skills/git-branch-pr-lifecycle/SKILL.md` location, compatibility rationale including the unverified Codex status, mandatory and optional invocation situations, safety boundaries, and authorization requirements; verify the ADR links to the Skill and cites `CONTRIBUTING.md`.
- [x] 2.4 Record the C4 levels 1-3 view required by `openspec/specs/engineering-standards` for this governance concern and the consequences, trade-offs, and operational implications; verify the ADR contains the C4 mapping and a consequences section.
- [x] 2.5 Verify the ADR describes durable policy only and does not duplicate the Skill's step-by-step operational instructions.

## 3. Contribution guidelines

- [x] 3.1 Add a focused subsection to the Developer section of `CONTRIBUTING.md` that identifies `git-branch-pr-lifecycle` by its exact ID, explains its purpose, and lists the mandatory invocation situations; verify the ID and every mandatory situation appear.
- [x] 3.2 Link `CONTRIBUTING.md` to `docs/adrs/0003-git-branch-pr-lifecycle.md` for the formal policy and state that the Skill is shared by Codex and OpenCode and must not be duplicated or allowed to diverge; verify the links resolve to existing files.
- [x] 3.3 Preserve the existing contribution workflow and avoid restating the Skill's detailed instructions; verify the issue, worktree, branch-protection, commit, versioning, specification-driven, and quality-gate sections are intact and no operational Git steps were copied from the Skill.

## 4. Compatibility verification

- [x] 4.1 Verify Skill structure and frontmatter: confirm `SKILL.md` exists at the expected path, has a valid `name` and `description`, and matches the Agent Skills convention used by the existing `.agents/skills/` entries.
- [x] 4.2 Verify OpenCode discovery compatibility using the installed OpenCode `1.19.4`: confirm `git-branch-pr-lifecycle` is discoverable from `.agents/skills/` and record the observed result and any limitation.
- [x] 4.3 Verify Codex discovery compatibility using the repository's supported Codex version: confirm project Skills under `.agents/skills/` are discovered, or record the exact version and limitation; do not assume compatibility from the convention alone.
- [x] 4.4 If either platform cannot discover the shared Skill, document the demonstrated incompatibility in ADR-0003 and design, and confirm no silent duplicate was added.

## 5. Consistency and validation

- [x] 5.1 Verify consistency between the Skill, ADR-0003, and `CONTRIBUTING.md`: the Skill ID, mandatory situations, safety boundaries, and shared-location statement agree, and none contradicts the Squash and Merge policy in `openspec/specs/repository-governance`.
- [x] 5.2 Verify the specification deltas encode the proposal's modified capabilities without conflicting with `add-contribution-workflow-enforcement` (enforcement owner) or the existing worktree, squash-merge, and post-merge specification-synchronization rules.
- [x] 5.3 Run `openspec validate add-git-branch-pr-lifecycle-skill --strict` and verify the change validates with no errors or warnings.
- [x] 5.4 Run `make quality-gate` and verify lint and tests pass.
- [x] 5.5 Verify documentation checks: all new and updated documents are in English, use fictitious portable examples, and contain no secrets, client-project data, or machine-specific paths.
