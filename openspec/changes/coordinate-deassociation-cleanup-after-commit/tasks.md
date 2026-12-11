# Tasks

## 1. Post-commit ordering

- [ ] 1.1 Order de-association and removal so the PostgreSQL state transition commits before any credential revocation or physical cleanup is requested.
- [ ] 1.2 Verify a failure or rollback before commit requests no cleanup or revocation.

## 2. Transactional Outbox obligation

- [ ] 2.1 Define a persistence port for recording the cleanup obligation and implement an infrastructure Outbox adapter that joins the owning application service's unit of work and database transaction.
- [ ] 2.2 Persist the cleanup obligation as an Outbox record in the same transaction as the business state transition; verify the business change and the obligation commit atomically and that no independent transaction is used.
- [ ] 2.3 Verify a failed business transaction leaves no committed obligation and a committed transition cannot silently lose its obligation.

## 3. Publication, delivery, and reconciliation

- [ ] 3.1 Verify the infrastructure publisher publishes committed obligations after commit, that broker unavailability does not invalidate the committed transition or destroy the pending obligation, and that publication failures are recoverable.
- [ ] 3.2 Verify delivery is at-least-once with idempotent consumers, correlation and causation identifiers are preserved, and exactly-once delivery is not claimed.
- [ ] 3.3 Make credential revocation and physical cleanup idempotent and retry-safe; verify duplicate delivery converges without a harmful repeated effect.
- [ ] 3.4 Detect and reconcile partial cleanup and revocation failures instead of reporting complete success or dropping them.
- [ ] 3.5 Represent pending or failed physical cleanup distinctly from the committed logical de-association or removal.

## 4. Boundary and validation

- [ ] 4.1 Verify the project domain expresses the obligation in transport-neutral terms and contains no RabbitMQ, exchange, queue, routing-key, Outbox, or Inbox concept.
- [ ] 4.2 Verify the application service depends only on the persistence port and that project registration does not import RabbitMQ, the orchestration module, the provisioning implementation, or a concrete messaging transport.
- [ ] 4.3 Verify physical resource cleanup remains owned by `add-restricted-execution-provisioning` and Outbox publication and delivery remain owned by `add-control-plane-orchestration`.
- [ ] 4.4 Add tests for commit-before-cleanup, atomic obligation persistence and rollback, crash recovery, publication failure recovery, idempotent retry, partial-failure reconciliation, and logical-versus-physical state; verify the suite passes.
- [ ] 4.5 Run `openspec validate coordinate-deassociation-cleanup-after-commit --strict` and verify the change validates.
