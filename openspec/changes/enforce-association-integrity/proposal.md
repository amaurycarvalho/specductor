# Proposal

## Why

The archived `add-project-registration` change required PostgreSQL to preserve closed association history and to prevent reopening or re-parenting, but its normative specification only names reopening and re-parenting. Other association fields, such as `began_at`, `ended_at`, and `is_primary`, are not explicitly frozen once an association is closed, and the database is not required to enforce timestamp ordering. The change also did not require concurrency tests proving that database uniqueness constraints remain authoritative when independent transactions race.

## What Changes

- Require that a closed association is a fully immutable historical record whose fields cannot be modified in place after closure.
- Require database-level enforcement (trigger or constraint) that agrees with application behavior, rather than relying exclusively on application validation.
- Define timezone-aware, UTC-canonical association temporal semantics for `began_at` and `ended_at`.
- Require a database check constraint that `ended_at` is not earlier than `began_at` whenever `ended_at` is not null.
- Preserve the ability to read historical closed associations.
- Require PostgreSQL integration tests using independent concurrent transactions for association creation, primary uniqueness, de-association, and closed-row modification, without relying on mocks, SQLite, timing, or sleeps.
- Require that concurrent failures are translated into meaningful domain outcomes without masking unrelated database errors.
- Distinguish database-enforced guarantees from application-level conflict handling.
- Add implementation tasks and tests; none are marked complete.

## Capabilities

### Modified Capabilities

- `project-registration`: Strengthens closed-association immutability at the database boundary and adds concurrency verification for association integrity.

## Impact

This change only refines the `project-registration` capability owned historically by the archived `add-project-registration` change. It does not modify the archived change, introduce execution or messaging concepts, or change the association model itself. It strengthens the database enforcement already anticipated by the archived change and adds PostgreSQL-backed verification.
