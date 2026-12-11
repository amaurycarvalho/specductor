# Tasks

## 1. Cancellation

- [x] 1.1 Enqueue an authorized durable cancellation command through the Outbox and verify it carries execution, attempt, correlation, and causation identity.
- [x] 1.2 Implement the command consumer path that invokes the adapter's runtime stop control using the persisted runtime reference.
- [x] 1.3 Record cancellation request and observed outcome separately, and verify a non-cooperative runtime cannot leave the execution waiting indefinitely.

## 2. Timeout

- [x] 2.1 Persist execution deadlines or expected timeout inputs and add Control Plane timeout evaluation; verify expiry produces a recorded outcome.
- [x] 2.2 Add timeout termination dispatch and verify runtime reports do not replace Control Plane timeout authority.

## 3. Missing responses and reconciliation

- [x] 3.1 Persist expected response/progress windows per execution attempt and implement missing-response detection; verify a persisted session alone is not treated as progress.
- [x] 3.2 Extend reconciliation to identify undispatched executions, unacknowledged commands, uncertain outcomes, stale executions, missing responses, dead-lettered messages, and retry/manual-intervention needs from PostgreSQL.
- [x] 3.3 Add tests for missing response, uncertain external outcome, runtime restart, and recovery decisions.
- [x] 3.4 Verify Control Plane restart reconstructs execution and session state from PostgreSQL without a live runtime, and that a new service instance can resume status and cancellation from the persisted runtime reference.

## 4. Runtime evidence

- [x] 4.1 Add fail-closed cancellation/timeout tests that do not require a real runtime.
- [ ] 4.2 Add actual-runtime cancellation and timeout tests in the Hermes homologation group; verify observed behavior and limitations are recorded.
- [x] 4.3 Run strict OpenSpec validation for this change.
