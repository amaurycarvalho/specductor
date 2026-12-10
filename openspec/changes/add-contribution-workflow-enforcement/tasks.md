# Tasks

## 1. CI checks

- [ ] 1.1 Implement Conventional Commits validation for commits and pull-request titles; verify an invalid title fails a required check.
- [ ] 1.2 Implement changelog and Semantic Versioning validation; verify a release without a changelog entry fails.
- [ ] 1.3 Implement trailer validation: `Co-authored-by:` humans only and `Assisted-by:` for tools or agents; verify an agent in `Co-authored-by:` is rejected.
- [ ] 1.4 Implement a check for specification artifacts and specification-to-implementation traceability; verify a behavior change without a change proposal and spec delta fails.
- [ ] 1.5 Implement a check that unmerged behavior stays in `openspec/changes/<change>/specs/` and that `openspec/specs/` is unchanged until merge.
- [ ] 1.6 Implement an English-documentation check for project-maintained documents, specifications, configuration descriptions, and examples.

## 2. Branch protection

- [ ] 2.1 Configure `main` for linear history, no direct pushes, required pull request, and required CI; verify a direct push and a merge commit are rejected.
- [ ] 2.2 Enable squash-only merging with the pull-request title as the squash message; verify the resulting message matches the title.
- [ ] 2.3 Add a branch-protection verification check; verify settings drift is reported.

## 3. Worktree workflow

- [ ] 3.1 Document and provide an optional local check for one-worktree-per-issue; verify the documented limitation is recorded.

## 4. Consistency

- [ ] 4.1 Verify contribution checks do not grant specification, execution, or delivery authority and do not conflict with the architecture and lifecycle boundaries of the referenced changes.
- [ ] 4.2 Verify a change to a platform message schema or messaging contract is treated as a behavior change requiring a spec delta and versioning rationale, without contribution checks deciding message compatibility or broker behavior.

## 5. Validation

- [ ] 5.1 Add tests for each check and run them against conforming and non-conforming fixtures; verify the suite passes.
- [ ] 5.2 Run `openspec validate add-contribution-workflow-enforcement --strict` and verify the change validates.
