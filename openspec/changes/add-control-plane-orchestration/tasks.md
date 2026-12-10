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

## 6. Messaging infrastructure

- [ ] 6.1 Define the platform-owned messaging abstraction (publish, consume, acknowledge, retry, message metadata, connection lifecycle) and keep RabbitMQ libraries, exchange names, queue names, and AMQP details in the infrastructure and adapter layers; verify the domain layer has no RabbitMQ dependency.
- [ ] 6.2 Define the versioned messaging contract for commands, events, and responses, including the standard envelope and schema-versioning rules; verify a message without mandatory envelope fields or containing sensitive data is rejected.
- [ ] 6.3 Implement the Transactional Outbox: persist business state and the Outbox record atomically, publish after commit, mark published only after broker confirmation, and support recovery, bounded retry, concurrency, duplicate publication, retention, cleanup, and backlog visibility; verify an interrupted publisher does not lose a message.
- [ ] 6.4 Implement the Transactional Inbox and idempotent consumers: commit the message identifier with the state change before acknowledging; verify duplicate delivery does not repeat the business operation and failure before commit leaves the message eligible for redelivery.
- [ ] 6.5 Configure durable topic exchanges, durable queues, persistent messages, publisher confirms, manual acknowledgements, bounded retry, and dead-letter queues for the MVP topology; verify exhausted or poison messages are dead-lettered and visible and that broker restart recovers durable queues.
- [ ] 6.6 Implement correlation, causation, and ordering handling with a defined per-execution ordering scope; verify stale, duplicated, or out-of-order messages do not produce an incorrect transition.
- [ ] 6.7 Implement execution recovery and reconciliation that identifies undispatched executions, unacknowledged commands, stale executions, missing responses, retry or manual-intervention needs, and dead-lettered messages; verify state is reconstructed from PostgreSQL and pending Outbox records publish once the broker returns.
- [ ] 6.8 Enforce messaging authorization and security: producers are authorized to publish, consumers validate against current state and policy, messages cannot grant permissions, components use separate least-privilege broker credentials, and broker interfaces stay internal; verify a message cannot grant an approval or capability.
- [ ] 6.9 Implement messaging observability for broker availability, queue depth, publication and consumer failures, retry counts, dead-letter volume, Outbox backlog, Inbox status, processing latency, stale executions, and reconciliation activity with correlation identifiers and no secrets; verify an execution can be traced end to end.
- [ ] 6.10 Implement the Hermes adapter translation between the platform messaging contract and the pinned Hermes protocol; verify dispatch and events flow through the messaging layer and Hermes is not made a direct RabbitMQ client.
- [ ] 6.11 Compose the shared `ActorContext` into the platform envelope when attribution is required, preserving correlation, causation, execution, project, and repository identifiers and versioning the actor context with the envelope schema; verify a single actor identity model is used and that receiving an actor context does not authenticate the actor or grant permission.
- [ ] 6.12 Implement orchestration-owned durable handoff for asynchronous audit events and for post-commit cleanup or revocation obligations produced by other capabilities; verify obligations are not lost between a PostgreSQL state change and publication, recovery and idempotent handling work, correlation and causation are preserved, and no exactly-once claim is made.

## 7. Execution persistence, eligibility, and audit

- [ ] 7.1 Persist Execution Request and Execution Session records with canonical project, repository, association, workspace, and specification references; verify no other capability maintains a competing execution record.
- [ ] 7.2 Enforce project eligibility before acceptance and dispatch by reading project lifecycle and association state; verify `suspended`, `archived`, `removed`, and no-primary cases are rejected.
- [ ] 7.3 Propagate the originating actor context across asynchronous execution work and record acceptance, lifecycle, approval, and eligibility decisions through the audit trail; verify each record carries the actor context.
- [ ] 7.4 Verify project registration owns lifecycle and association state while this change only reads it for eligibility, with no duplicated tables or application services.

## 8. Validation

- [ ] 8.1 Add automated tests for authorization, transitions, event mapping, approvals, cancellation, reports, idempotency, Outbox and Inbox reliability, retry and dead-letter handling, reconciliation, recovery, adapter replacement, execution persistence, eligibility, and actor/audit integration; verify the suite passes.
- [ ] 8.2 Run `openspec validate add-control-plane-orchestration --strict` and verify the change validates.
