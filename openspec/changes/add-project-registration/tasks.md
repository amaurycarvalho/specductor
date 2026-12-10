# Tasks

## 1. Project domain

- [ ] 1.1 Define the Project aggregate and Repository entity with mandatory project identity; verify duplicate project identity is rejected.
- [ ] 1.2 Implement project registration validation against configuration and policy references; verify missing references fail closed.
- [ ] 1.3 Implement the single-primary-repository profile while preserving the multi-repository association model; verify a second repository can be associated without merging records.

## 2. Execution records

- [ ] 2.1 Implement project-scoped Execution Request and Execution Session records with workspace and specification references; verify a record without project identity is rejected.
- [ ] 2.2 Implement project-scoped queries; verify a query returns only records for the requested project.
- [ ] 2.3 Record Git Issue and Pull Request references as external attributes; verify they do not replace execution records.

## 3. Removal and retention

- [ ] 3.1 Implement authorized project removal that rejects projects with active executions; verify the rejection reports the active executions.
- [ ] 3.2 Integrate audit and retention behavior with `docs/misc/data-retention-and-recovery.md`; verify audit records survive project removal.

## 4. Validation

- [ ] 4.1 Add automated tests for registration, association, execution records, scoping, and removal; verify the suite passes.
- [ ] 4.2 Run `openspec validate add-project-registration --strict` and verify the change validates.
