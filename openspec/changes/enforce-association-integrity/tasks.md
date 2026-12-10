# Tasks

## 1. Closed-association immutability

- [ ] 1.1 Broaden the PostgreSQL guard trigger so it permits only the legitimate `active` to `closed` transition, then rejects every update to a row already in `closed` status, including `began_at`, `ended_at`, `is_primary`, `project_id`, `repository_id`, any persisted actor reference, and `status`.
- [ ] 1.2 Verify direct database updates to closed associations are rejected while the active-to-closed transition is allowed.
- [ ] 1.3 Translate database rejection of closed-association mutations into a meaningful domain error and verify it is not reported as success.

## 2. Temporal semantics and read guarantees

- [ ] 2.1 Verify `began_at` and any `ended_at` are timezone-aware and persisted and compared in UTC, with `began_at` the effective instant and `ended_at` the cessation instant.
- [ ] 2.2 Verify an active association has a null `ended_at` and a closed association has a non-null `ended_at`.
- [ ] 2.3 Add a database check constraint enforcing `ended_at >= began_at` whenever `ended_at` is not null; verify an invalid closed interval is rejected.
- [ ] 2.4 Verify historical closed associations remain readable and that immutability does not block queries.

## 3. Concurrency verification

- [ ] 3.1 Add PostgreSQL integration tests using independent transactions that race two association creations for the same repository; verify at most one active association survives.
- [ ] 3.2 Add PostgreSQL integration tests using independent transactions that race primary-association establishment for the same project; verify at most one active primary survives.
- [ ] 3.3 Add PostgreSQL integration tests using independent transactions that race de-association and modifications of closed rows; verify the final persisted state satisfies the active-association and immutability invariants.
- [ ] 3.4 Verify a transaction that loses a race and rolls back leaves no partial association state.
- [ ] 3.5 Verify concurrency tests are deterministic, coordinate transactions explicitly, and do not rely on sleeps, mocks, or SQLite.
- [ ] 3.6 Verify uniqueness and integrity failures are translated into domain conflicts while unrelated database errors are surfaced unchanged.
- [ ] 3.7 Document which guarantees are database-enforced and which are application-level conflict handling.

## 4. Validation

- [ ] 4.1 Run the PostgreSQL-backed association integrity suite and verify it passes.
- [ ] 4.2 Run `openspec validate enforce-association-integrity --strict` and verify the change validates.
