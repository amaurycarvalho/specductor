# Tasks

## 1. CI checks

- [ ] 1.1 Implement Conventional Commits validation for commits and pull-request titles; verify an invalid title fails a required check.
- [ ] 1.2 Implement changelog and Semantic Versioning validation; verify a release without a changelog entry fails.
- [ ] 1.3 Implement trailer validation: `Co-authored-by:` humans only and `Assisted-by:` for tools or agents; verify an agent in `Co-authored-by:` is rejected.

## 2. Branch protection

- [ ] 2.1 Configure `main` for linear history, no direct pushes, required pull request, and required CI; verify a direct push and a merge commit are rejected.
- [ ] 2.2 Enable squash-only merging with the pull-request title as the squash message; verify the resulting message matches the title.
- [ ] 2.3 Add a branch-protection verification check; verify settings drift is reported.

## 3. Worktree workflow

- [ ] 3.1 Document and provide an optional local check for one-worktree-per-issue; verify the documented limitation is recorded.

## 4. Validation

- [ ] 4.1 Add tests for each check and run them against conforming and non-conforming fixtures; verify the suite passes.
- [ ] 4.2 Run `openspec validate add-contribution-workflow-enforcement --strict` and verify the change validates.
