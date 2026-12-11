# Proposal

## Why

Execution and approval transitions are last-writer-wins: state is loaded, changed in memory, and saved unconditionally. Concurrent completion/failure or approval decisions can overwrite each other, terminal state can be replaced, event sequence 0 bypasses stale checks, and execution bindings are not enforced as a composite database invariant. This is **BLOCK-02**, with **HIGH-05** and **MEDIUM-06**.

## What Changes

- Add optimistic concurrency control for execution and approval transitions.
- Add terminal-state immutability enforcement.
- Add unique event sequence constraints and sequence-safe duplicate handling.
- Enforce canonical project/repository/association binding consistency in PostgreSQL.
- Define conflict behavior and retry expectations.
- Add real PostgreSQL concurrency tests using independent transactions and sessions.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `execution-lifecycle`: Adds concurrency-safe transitions, terminal immutability, sequence uniqueness, and canonical binding integrity.
- `messaging-infrastructure`: Adds transactionally safe duplicate and concurrent Inbox processing requirements.

## Impact

Affected code: execution and approval persistence, migrations, application conflict handling, event ingestion, tests. Depends on `add-control-plane-orchestration` baseline and the PostgreSQL conventions in `project-registration` and `messaging-infrastructure`. Blocks archiving `add-control-plane-orchestration`: yes.
