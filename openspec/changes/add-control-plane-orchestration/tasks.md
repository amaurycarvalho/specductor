# Tasks

## 1. Execution contract

- [ ] 1.1 Define the versioned execution contract record with identity, project/repository binding, capabilities, references, timeout, cancellation, status, evidence, approval, correlation, and recovery fields; verify a contract missing a binding is rejected.
- [ ] 1.2 Define and version the platform integration contract and dispatch envelope; verify the envelope carries only Control Plane-authorized context and capabilities.
- [ ] 1.3 Implement capability authorization that narrows capabilities to project policy and rejects extra capabilities; verify denials are recorded.
- [ ] 1.4 Implement timeout and cancellation semantics; verify an authorized cancellation is recorded and produces an outcome.

## 2. Lifecycle and events

- [ ] 2.1 Implement the execution state machine with the allowed transitions in `design.md`; verify invalid transitions are rejected.
- [ ] 2.2 Implement validated status reporting and idempotent duplicate reports; verify reports for unknown or mismatched identities are rejected.
- [ ] 2.3 Implement the three-layer event model and map runtime-specific events to stable platform-level events; verify an unmapped event is recorded without a state change.
- [ ] 2.4 Implement interruption and recovery states with authorized retry, cleanup, or abandonment decisions; verify each decision is audited.

## 3. Approvals and clarification

- [ ] 3.1 Implement the approval and clarification request round-trip: runtime request, adapter forward, Control Plane evaluation, human decision when required, persistence, and authorized response; verify a runtime request is never treated as approval.
- [ ] 3.2 Verify self-approval is rejected and uncorrelated requests are recorded and denied.

## 4. Integration boundary and recovery

- [ ] 4.1 Define the platform-owned orchestration interface and implement a first adapter (Hermes Agent candidate) behind it; verify the Control Plane retains state when the adapter is replaced.
- [ ] 4.2 Implement event correlation by execution and attempt identity, idempotent duplicate and delayed event processing, and lost-delivery reconciliation; verify state converges.
- [ ] 4.3 Implement session creation, activation, resumption, and recovery across runtime and Control Plane restarts from persisted state; verify recovery does not rely on a live runtime session.
- [ ] 4.4 Keep governance, specification, execution, Git, and delivery states distinct; verify a pull request alone cannot advance execution state.

## 5. Protocol homologation

- [ ] 5.1 Homologate the pinned Hermes version for protocol compatibility, authentication, session behavior, cancellation, approvals, event delivery, and recovery; verify each verified capability is recorded as evidence and unverified capabilities are excluded.

## 6. Validation

- [ ] 6.1 Add automated tests for authorization, transitions, event mapping, approvals, cancellation, reports, idempotency, recovery, and adapter replacement; verify the suite passes.
- [ ] 6.2 Run `openspec validate add-control-plane-orchestration --strict` and verify the change validates.
