# Tasks

## 1. Project, repository identity, and associations

- [x] 1.1 Define the Project aggregate with canonical UUIDv7 id, mutable slug, retained aliases, display name, profile selections, and lifecycle state; verify a duplicate project slug and an alias collision are rejected.
- [x] 1.2 Define Repository as a canonical identity independent of any project (provider, external identifier, locator, default branch, metadata); verify `(provider, external_id)` uniqueness and that a repository can exist with no active association.
- [x] 1.3 Define ProjectRepositoryAssociation with id, project, repository, `active`/`closed` status, start and end times, and primary flag; verify a closed association is never reopened and re-association creates a new record.
- [x] 1.4 Enforce one active association per repository and at most one active primary association per project with PostgreSQL constraints, not application validation alone; verify the database rejects two active owners, two primaries, or a reopened/re-parented closed association.
- [x] 1.5 Implement deterministic primary promotion (earliest start time, then smallest repository canonical id) and record it; verify promotion is reproducible and audited.

## 2. Configuration profile selections

- [x] 2.1 Store pinned `ConfigurationProfileSelection` references resolved through `add-configuration-profile-registry`; verify a floating or unversioned selection is rejected.
- [x] 2.2 Validate the four required selections and fail closed on missing, unresolvable, or inconsistent references; verify registration is rejected with the invalid reference reported.

## 3. Project lifecycle

- [x] 3.1 Implement the four lifecycle states and the guarded transitions from `design.md`; verify invalid transitions are rejected and every transition is audited.
- [x] 3.2 Implement suspension (block new executions, allow running executions to finish or be cancelled/cleaned up); verify new execution eligibility is denied in `suspended`.
- [x] 3.3 Implement archive and unarchive requiring no active executions; verify archive is rejected with active executions and unarchive returns the project to `active`.
- [x] 3.4 Implement visibility: default lists show `active` and `suspended`, admin and audit queries include `archived` and `removed`, and lifecycle records remain queryable in every state.
- [x] 3.5 Verify `removed` is terminal and its canonical id and slug are never reused by default; verify no transition returns a `removed` project to another state.
- [x] 3.6 Make lifecycle transitions idempotent; verify repeating a completed transition with the same actor and intent has no duplicate effect or audit event.

## 4. Actor and audit integration

- [x] 4.1 Require a valid actor context for registration and every lifecycle transition; verify an operation without actor context is rejected or quarantined.
- [x] 4.2 Record lifecycle transitions and primary promotions through `add-audit-trail` with actor context and outcome; verify audit records are produced for each transition.

## 5. De-association and removal

- [x] 5.1 Implement association closure guarded by no active executions for the repository; verify credentials are revoked, temporary data cleaned, and repository identity and history retained.
- [x] 5.2 Implement re-association through a new association record preserving the repository canonical identity and prior history; verify the closed association is left untouched.
- [x] 5.3 Implement authorized project removal that rejects active executions, closes active associations, revokes credentials, and retains repository identities, association history, and audit evidence.

## 6. Execution relationship boundary

- [x] 6.1 Expose canonical project, repository, and association identifiers and the execution relationship reference; verify execution records owned by `add-control-plane-orchestration` can reference them without duplicating persistence.
- [x] 6.2 Verify the project domain model contains no ExecutionRequest or ExecutionSession persistence and no broker-specific concepts.

## 7. Migration

- [x] 7.1 Correct the initial migration `0001_project_registration.py` before the initial commit to separate canonical `repositories` from `project_repository_associations` with the required PostgreSQL-enforced uniqueness and closed-history constraints; verify it applies on a clean database and preserves initial ownership data.

## 8. Validation

- [x] 8.1 Add automated tests for registration, repository identity, associations, primary promotion, profile selections, lifecycle, actor/audit integration, de-association, and removal; verify the suite passes.
- [x] 8.2 Run `openspec validate add-project-registration --strict` and verify the change validates.
