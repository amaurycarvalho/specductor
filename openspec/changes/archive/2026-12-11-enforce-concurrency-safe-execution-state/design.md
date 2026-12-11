# Design

## Context

Execution and approval persistence currently updates rows unconditionally. The review identified last-writer-wins races and no database protection for terminal state or event ordering. PostgreSQL remains authoritative.

## Decisions

### 1. Optimistic concurrency with version columns

Add `version` columns to execution and approval records. A transition loads the current version and commits with `UPDATE ... WHERE id = :id AND version = :expected_version`. Zero rows updated becomes a domain conflict. This avoids long-lived row locks across application logic and matches the existing synchronous session model.

### 2. Terminal states are immutable

Terminal execution and approval rows cannot change state again. A database trigger or conditional update rejects terminal mutation, with application-level conflict handling for clear errors.

### 3. Event sequence uniqueness and diagnostic ordering

Add a unique constraint on `(execution_id, attempt, sequence)` and require a meaningful sequence or equivalent ordering mechanism for every state-changing runtime event. Diagnostic events that lack a runtime sequence use message identity for deduplication, are persisted as diagnostic only, and cannot change lifecycle state or bypass state-ordering protections. Diagnostic events also record Inbox identity so duplicate delivery does not duplicate diagnostics.

### 4. Binding integrity

Make project/repository/association binding a database invariant. Add the necessary unique key on the association and a composite foreign key or equivalent constraint from executions so a mismatched binding is rejected by PostgreSQL.

### 5. Conflict behavior

Concurrent writers receive an explicit concurrency conflict. The application does not silently retry terminal transitions. Callers may retry idempotent reports only after re-reading state.

### 6. Tests use real PostgreSQL transactions

Concurrency tests use independent sessions and transactions, explicit barriers or locks, and no sleeps. They verify at most one transition commits, terminal state cannot be overwritten, duplicate sequences fail, and Inbox races do not duplicate effects.

## Migration Plan

1. Add version columns with safe defaults.
2. Add event sequence uniqueness and binding constraints.
3. Add terminal-state protection.
4. Update persistence to conditional updates and conflict mapping.
5. Add migration and concurrency tests.
