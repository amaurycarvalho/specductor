# Design

## Context

The archived `add-project-registration` change required PostgreSQL to preserve closed association history and to prevent reopening or re-parenting, and it anticipated database triggers and constraints instead of application-only validation. See `openspec/changes/archive/2026-12-10-add-project-registration/design.md` Decision 3. Its normative specification covers only reopening and re-parenting and does not name the remaining association fields, timestamp semantics, or concurrency verification.

The existing model already uses timezone-aware `began_at` and nullable `ended_at`, defaulting `began_at` to the current UTC instant, and enforces `ended_at` null when active and non-null when closed. The initial migration's guard trigger only blocks project/repository changes and reopening; it does not freeze the other fields of a closed row, and there is no `ended_at >= began_at` constraint. The smallest coherent correction is therefore to broaden the existing guard trigger and add the timestamp check, not to change the domain fields or business behavior.

This change strengthens that database contract without reopening the archived change or altering the association model.

## Goals / Non-Goals

**Goals:**

- Define timezone-aware, UTC-canonical association temporal semantics.
- Make every field of a closed association immutable after closure.
- Enforce immutability with PostgreSQL triggers or constraints that agree with application behavior.
- Enforce `ended_at >= began_at` whenever `ended_at` is not null.
- Preserve read access to closed history.
- Verify uniqueness and immutability guarantees under independent concurrent transactions using PostgreSQL.
- Translate concurrency failures into meaningful domain outcomes without masking unrelated errors.

**Non-Goals:**

- Change the association fields, status set, or lifecycle.
- Introduce SQLite or mock-only testing as a substitute for PostgreSQL integration tests.
- Add execution, messaging, or orchestration concepts.
- Modify the archived `add-project-registration` change.

## Decisions

### 1. Closure freezes the entire row

The only permitted closed-association write is the transition that closes an active association and sets its end time. After that, the row is historical evidence: `began_at`, `ended_at`, `is_primary`, `project_id`, `repository_id`, any persisted actor reference, `status`, and any other field are frozen. Re-association is expressed by inserting a new row, never by editing a closed one.

### 2. The database is the authority for history

Immutability is enforced by a PostgreSQL guard trigger, not only by application validation. The trigger permits the legitimate `active` to `closed` transition and rejects every update where the stored row is already `closed`, so a direct database update or an application bug cannot rewrite history. Application checks may improve error messages but are never the sole guarantee. This continues the archived change's principle that database-enforced integrity is authoritative.

### 3. Temporal semantics are timezone-aware and UTC-canonical

`began_at` is the instant the association became effective and `ended_at` is the instant it ceased to be effective. Both are comparable, timezone-aware instants persisted and compared in UTC. An active association has a null `ended_at`; a closed association has a non-null `ended_at`. This matches the existing model and requires no field or behavior change.

### 4. Timestamp ordering is a database invariant

A check constraint requires `ended_at >= began_at` whenever `ended_at` is not null. This prevents nonsensical closed intervals and is enforced independently of application code.

### 5. Concurrency is verified with real transactions

Database uniqueness and immutability constraints are only meaningful under concurrency. Tests use independent PostgreSQL transactions to race association creation, primary-association changes, de-association, and modifications of closed rows. They do not use SQLite, mocks, or sleeps, and they coordinate transactions explicitly so results are deterministic.

### 6. Conflicts are translated, not masked

A losing uniqueness race is a domain conflict. An unrelated database error is not. The application distinguishes the two so operators and callers see accurate outcomes and unexpected failures are not hidden behind a conflict message.

### 7. Guarantees are documented by owner

Each verified invariant is identified as database-enforced or application-level conflict handling. This keeps the evidence honest and prevents future changes from relying on application logic for an invariant PostgreSQL must enforce.

## Risks / Trade-offs

- [Trigger maintenance] -> Keep the trigger focused on the closed-state row guard while allowing the single active-to-closed transition.
- [Timestamp timezone mismatch] -> Persist and compare in UTC and require timezone-aware values.
- [Flaky concurrency tests] -> Coordinate transactions explicitly and avoid sleeps.
- [Conflict masking] -> Distinguish unique-violation codes from other database errors.

## Migration Plan

1. Add the temporal semantics, immutability, timestamp, readability, concurrency, translation, and guarantee-ownership requirements through this change delta.
2. Broaden the PostgreSQL guard trigger so it allows the active-to-closed transition and freezes the entire closed row, and add the `ended_at >= began_at` check constraint.
3. Implement application error translation for database rejections.
4. Implement PostgreSQL-backed concurrency tests for association creation, primary changes, de-association, and closed-row modification.
5. The existing association columns already use timezone-aware timestamps with UTC defaults; no column migration is required beyond the added trigger and constraint.
