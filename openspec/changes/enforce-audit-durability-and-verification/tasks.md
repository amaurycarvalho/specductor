# Tasks

## 1. Incident recording contract

- [ ] 1.1 Define an explicit incident-recorder contract for required audit-write failures and require a durable production implementation; verify a no-op incident recorder fails the production composition.
- [ ] 1.2 Implement combined audit-and-incident failure behavior: the operation is not reported successful and the failure is surfaced as an operational error; verify no false success audit record is written.
- [ ] 1.3 Verify incident records remain distinct operational evidence and never substitute for a required audit record.

## 2. Denial-record transaction ownership

- [ ] 2.1 Make the application service own the transaction boundary for denial and accountability records and commit or roll back them with the business transaction.
- [ ] 2.2 Verify a denial is reported as durably recorded only after commit, that a rollback persists nothing, and that a persistence failure follows the incident requirement.
- [ ] 2.3 Verify no undocumented caller commit is required and no second transaction manager or unnecessary persistence abstraction is introduced.

## 3. Asynchronous handoff ownership

- [ ] 3.1 Reference orchestration-owned Outbox/Inbox for durable asynchronous audit handoff without duplicating Outbox/Inbox implementation tasks; verify audit defines phase semantics and record content only.
- [ ] 3.2 Verify required audit events are not lost between a PostgreSQL state change and asynchronous publication, that recovery and retries are orchestration-owned, and that correlation and causation are preserved.
- [ ] 3.3 Verify delivery is stated as at-least-once with idempotent handling rather than exactly-once, with PostgreSQL authoritative and RabbitMQ as transport.

## 4. Idempotency and validation

- [ ] 4.1 Add PostgreSQL-backed tests for duplicate audit operations and concurrent duplicate submissions using independent transactions; verify a single audit event is recorded and the outcome is deterministic without relying on sleeps.
- [ ] 4.2 Add tests for persistence and commit failures verifying that no audit event is recorded and the failure follows the incident requirement.
- [ ] 4.3 Add tests proving that missing or failing incident recording cannot silently satisfy the durability contract.
- [ ] 4.4 Run the audit durability and idempotency suite and verify it passes.
- [ ] 4.5 Run `openspec validate enforce-audit-durability-and-verification --strict` and verify the change validates.
