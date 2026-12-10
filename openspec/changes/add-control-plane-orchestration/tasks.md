# Tasks

## 1. Execution contract

- [ ] 1.1 Define the versioned execution contract record with identity, project/repository binding, capabilities, references, timeout, cancellation, status, evidence, and recovery fields; verify a contract missing a binding is rejected.
- [ ] 1.2 Implement capability authorization that narrows capabilities to project policy and rejects extra capabilities; verify denials are recorded.
- [ ] 1.3 Implement timeout and cancellation semantics; verify an authorized cancellation is recorded and produces an outcome.

## 2. Lifecycle

- [ ] 2.1 Implement the execution state machine with the allowed transitions in `design.md`; verify invalid transitions are rejected.
- [ ] 2.2 Implement validated status reporting and idempotent duplicate reports; verify reports for unknown or mismatched identities are rejected.
- [ ] 2.3 Implement interruption and recovery states with authorized retry, cleanup, or abandonment decisions; verify each decision is audited.

## 3. Integration boundary

- [ ] 3.1 Define the orchestrator integration boundary and implement a first adapter (Hermes Agent candidate) behind it; verify the Control Plane retains state when the adapter is replaced.
- [ ] 3.2 Keep governance, specification, execution, Git, and delivery states distinct; verify a pull request alone cannot advance execution state.

## 4. Validation

- [ ] 4.1 Add automated tests for authorization, transitions, cancellation, reports, and recovery; verify the suite passes.
- [ ] 4.2 Run `openspec validate add-control-plane-orchestration --strict` and verify the change validates.
