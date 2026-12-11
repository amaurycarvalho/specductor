# Tasks

## 1. Persistence model and migration

- [ ] 1.1 Add execution and approval version columns with safe defaults and verify migration upgrade/downgrade on PostgreSQL.
- [ ] 1.2 Add a unique event sequence constraint on execution, attempt, and sequence; verify duplicate inserts are rejected.
- [ ] 1.3 Add canonical project/repository/association binding constraints and verify mismatched inserts are rejected.
- [ ] 1.4 Add terminal-state immutability enforcement at the database boundary and verify direct updates cannot replace terminal state.

## 2. Application concurrency handling

- [ ] 2.1 Replace unconditional execution saves with version-checked conditional updates and map zero-row updates to a domain concurrency conflict.
- [ ] 2.2 Replace unconditional approval saves with version-checked conditional updates and reject stale or concurrent decisions.
- [ ] 2.3 Require a meaningful sequence or equivalent ordering mechanism for state-changing runtime events; make diagnostic events without a sequence use message identity for deduplication and verify they cannot bypass ordering or change state.
- [ ] 2.4 Ensure conflict handling does not silently retry terminal or approval transitions.

## 3. Concurrency tests

- [ ] 3.1 Add PostgreSQL concurrency tests using independent sessions for competing execution completion/failure transitions; verify only one commits.
- [ ] 3.2 Add PostgreSQL concurrency tests for competing grant/reject approval decisions; verify only one commits.
- [ ] 3.3 Add terminal-state immutability tests for execution and approval records.
- [ ] 3.4 Add duplicate event sequence, state-changing event without ordering, diagnostic event without sequence, and duplicate Inbox delivery tests under concurrent execution.
- [ ] 3.5 Add binding-integrity tests for mismatched project, repository, and association references.
- [ ] 3.6 Verify concurrency tests coordinate explicitly and do not rely on sleeps or mocks.

## 4. Validation

- [ ] 4.1 Run the PostgreSQL-backed concurrency suite and verify it passes.
- [ ] 4.2 Run strict OpenSpec validation for this change and affected capabilities.
