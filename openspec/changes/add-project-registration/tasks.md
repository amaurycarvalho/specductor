# Tasks

## 1. Project domain

- [x] 1.1 Define the Project aggregate and Repository entity with canonical UUIDv7 ids, a mutable project slug with retained aliases, and repository `provider`/`external_id`/`locator`; verify a duplicate project slug and an actively associated repository are rejected.
- [ ] 1.2 Implement project registration validation against configuration and policy references; verify missing references fail closed.
- [ ] 1.3 Implement the single-primary-repository profile while preserving the multi-repository association model; verify a second repository can be associated without merging records.
- [ ] 1.4 Implement repository association status and partial uniqueness of `(provider, external_id)` among active associations; verify a detached repository can be re-bound without allowing two active owners.

## 2. Project lifecycle

- [ ] 2.1 Implement the four lifecycle states (`active`, `suspended`, `archived`, `removed`) and the guarded transitions from Decision 8; verify invalid transitions are rejected and each transition is audited.
- [ ] 2.2 Implement suspension: block new executions while letting running executions finish or be cancelled or cleaned up by an authorized actor; verify new execution requests are rejected in `suspended`.
- [ ] 2.3 Implement archive and unarchive requiring no active executions; verify archive is rejected with active executions and unarchive returns the project to `active` under authorization.
- [ ] 2.4 Implement visibility rules: default lists show `active` and `suspended`, admin and audit queries include `archived` and `removed`, and audit/lifecycle transitions stay queryable in every state.
- [ ] 2.5 Verify `removed` is terminal and its canonical id and slug are never reused; verify no transition returns a `removed` project to `active`.

## 3. Execution records

- [ ] 3.1 Implement project-scoped Execution Request and Execution Session records with workspace and specification references; verify a record without project identity is rejected.
- [ ] 3.2 Implement project-scoped queries; verify a query returns only records for the requested project.
- [ ] 3.3 Record Git Issue and Pull Request references as external attributes; verify they do not replace execution records.
- [ ] 3.4 Record an orchestration runtime session identity as a correlated attribute, not as the Execution Session record; verify replacing the runtime preserves execution and audit records.
- [ ] 3.5 Verify Project, Repository, Execution Request, Execution Session, Workspace, Specification, GitHub Issue, and Pull Request remain distinct records with explicit references.
- [ ] 3.6 Expose stable canonical identifiers for message correlation and verify the project domain model contains no broker-specific concepts; verify an asynchronous operation can correlate by canonical identifier rather than a mutable slug or locator.

## 4. Repository de-association

- [ ] 4.1 Implement repository detach with the required guards: no active executions for that repository, and the project retains at least one repository while active or suspended; verify credentials are revoked, temporary data cleaned, and history retained.
- [ ] 4.2 Implement re-association of a detached repository preserving its canonical id and prior history; verify re-association is rejected while the repository is actively associated with another project.
- [ ] 4.3 Verify execution, audit, log, and artifact history stays bound to the project identity captured at creation across detach and re-association.

## 5. Removal and retention

- [ ] 5.1 Implement authorized project removal that rejects projects with active executions and detaches all repositories; verify the rejection reports the active executions and repository history is retained.
- [ ] 5.2 Integrate audit and retention behavior with `docs/misc/data-retention-and-recovery.md`; verify audit records survive project removal.

## 6. Validation

- [ ] 6.1 Add automated tests for registration, association, lifecycle, detach/re-association, execution records, scoping, and removal; verify the suite passes.
- [ ] 6.2 Run `openspec validate add-project-registration --strict` and verify the change validates.
