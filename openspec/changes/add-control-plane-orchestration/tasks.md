# Tasks

## 1. Execution contract

- [x] 1.1 Define the versioned execution contract record with identity, project/repository binding, capabilities, references, timeout, cancellation, status, evidence, approval, correlation, and recovery fields; verify a contract missing a binding is rejected.
- [x] 1.2 Define and version the platform integration contract and dispatch envelope; verify the envelope carries only the contract's context and capability set and no caller-added context. Trusted authorization of that capability set is owned by `enforce-trusted-execution-authorization`.
- [x] 1.3 Implement capability authorization that narrows capabilities to project policy and rejects extra capabilities; verify denials are recorded.
- [ ] 1.4 Implement timeout and cancellation semantics; verify an authorized cancellation is recorded and produces an outcome.

## 2. Lifecycle and events

- [x] 2.1 Implement the execution state machine with the allowed transitions in `design.md`; verify invalid transitions are rejected.
- [ ] 2.2 Implement validated status reporting and idempotent duplicate reports; verify reports for unknown or mismatched identities are rejected.
- [x] 2.3 Implement the three-layer event model and map runtime-specific events to stable platform-level events; verify an unmapped event is recorded without a state change.
- [x] 2.4 Implement interruption and recovery states with retry, cleanup, or abandonment decisions; verify each decision is audited. Authorization of those decisions is owned by `enforce-trusted-execution-authorization`.

## 3. Approvals and clarification

- [ ] 3.1 Implement the approval and clarification request round-trip: runtime request, adapter forward, Control Plane evaluation, human decision when required, persistence, and authorized response; verify a runtime request is never treated as approval.
- [ ] 3.2 Verify self-approval is rejected and uncorrelated requests are recorded and denied.

## 4. Integration boundary and recovery

- [ ] 4.1 Define the platform-owned orchestration interface and implement a first adapter (Hermes Agent candidate) behind it; verify the Control Plane retains state when the adapter is replaced.
- [ ] 4.2 Implement event correlation by execution and attempt identity, idempotent duplicate and delayed event processing, and lost-delivery reconciliation; verify state converges.
- [ ] 4.3 Implement session creation, activation, resumption, and recovery across runtime and Control Plane restarts from persisted state; verify recovery does not rely on a live runtime session.
- [x] 4.4 Keep governance, specification, execution, Git, and delivery states distinct; verify a pull request alone cannot advance execution state.

## 5. Protocol homologation

- [ ] 5.1 Homologate the pinned Hermes version for protocol compatibility, authentication, session behavior, cancellation, approvals, event delivery, and recovery; verify each verified capability is recorded as evidence and unverified capabilities are excluded.

## 6. Messaging infrastructure

- [x] 6.1 Define the platform-owned messaging abstraction (publish, consume, acknowledge, retry, message metadata, connection lifecycle) and keep RabbitMQ libraries, exchange names, queue names, and AMQP details in the infrastructure and adapter layers; verify the domain layer has no RabbitMQ dependency.
- [x] 6.2 Define the versioned messaging contract for commands, events, and responses, including the standard envelope and schema-versioning rules; verify a message without mandatory envelope fields or containing sensitive data is rejected.
- [x] 6.3 Implement the Transactional Outbox: persist business state and the Outbox record atomically, publish after commit, mark published only after broker confirmation, and support recovery, bounded retry, concurrency, duplicate publication, retention, cleanup, and backlog visibility; verify an interrupted publisher does not lose a message.
- [ ] 6.4 Implement the Transactional Inbox and idempotent consumers: commit the message identifier with the state change before acknowledging; verify duplicate delivery does not repeat the business operation and failure before commit leaves the message eligible for redelivery.
- [x] 6.5 Configure durable topic exchanges, durable queues, persistent messages, publisher confirms, manual acknowledgements, bounded retry, and dead-letter queues for the MVP topology; verify exhausted or poison messages are dead-lettered and visible and that broker restart recovers durable queues.
- [x] 6.6 Implement correlation, causation, and ordering handling with a defined per-execution ordering scope; verify stale, duplicated, or out-of-order messages do not produce an incorrect transition.
- [ ] 6.7 Implement execution recovery and reconciliation that identifies undispatched executions, unacknowledged commands, stale executions, missing responses, retry or manual-intervention needs, and dead-lettered messages; verify state is reconstructed from PostgreSQL and pending Outbox records publish once the broker returns.
- [x] 6.8 Enforce messaging authorization and security: producers are authorized to publish, consumers validate against current state and policy, messages cannot grant permissions, components use separate least-privilege broker credentials, and broker interfaces stay internal; verify a message cannot grant an approval or capability.
- [ ] 6.9 Implement messaging observability for broker availability, queue depth, publication and consumer failures, retry counts, dead-letter volume, Outbox backlog, Inbox status, processing latency, stale executions, and reconciliation activity with correlation identifiers and no secrets; verify an execution can be traced end to end.
- [ ] 6.10 Implement the Hermes adapter translation between the platform messaging contract and the pinned Hermes protocol; verify dispatch and events flow through the messaging layer and Hermes is not made a direct RabbitMQ client.
- [x] 6.11 Compose the shared `ActorContext` into the platform envelope when attribution is required, preserving correlation, causation, execution, project, and repository identifiers and versioning the actor context with the envelope schema; verify a single actor identity model is used and that receiving an actor context does not authenticate the actor or grant permission.
- [x] 6.12 Implement orchestration-owned durable handoff for asynchronous audit events and for post-commit cleanup or revocation obligations produced by other capabilities; verify obligations are not lost between a PostgreSQL state change and publication, recovery and idempotent handling work, correlation and causation are preserved, and no exactly-once claim is made.

## 7. Execution persistence, eligibility, and audit

- [x] 7.1 Persist Execution Request and Execution Session records with canonical project, repository, association, workspace, and specification references; verify no other capability maintains a competing execution record.
- [x] 7.2 Enforce project eligibility before acceptance and dispatch by reading project lifecycle and association state; verify `suspended`, `archived`, `removed`, and no-primary cases are rejected.
- [x] 7.3 Propagate the originating actor context across asynchronous execution work and record acceptance, lifecycle, approval, and eligibility decisions through the audit trail; verify each record carries the actor context.
- [x] 7.4 Verify project registration owns lifecycle and association state while this change only reads it for eligibility, with no duplicated tables or application services.

## 8. Validation

- [ ] 8.1 Add automated tests for authorization, transitions, event mapping, approvals, cancellation, reports, idempotency, Outbox and Inbox reliability, retry and dead-letter handling, reconciliation, recovery, adapter replacement, execution persistence, eligibility, and actor/audit integration; verify the suite passes.
- [x] 8.2 Run `openspec validate add-control-plane-orchestration --strict` and verify the change validates.

## Review reconciliation

The 2026-12-11 architectural review blocked archiving. The following completed-task claims are withdrawn and reclassified into focused changes; they are not considered implemented by this change until those changes land and are reviewed.

- BLOCK-01 / HIGH-02: trusted execution and messaging authorization -> `enforce-trusted-execution-authorization`.
- BLOCK-02 / HIGH-05 / MEDIUM-06: concurrency, terminal immutability, sequence uniqueness, binding integrity -> `enforce-concurrency-safe-execution-state`.
- BLOCK-03: fail-closed Hermes dispatch -> `enforce-fail-closed-runtime-dispatch`.
- HIGH-01 / MEDIUM-03 / MEDIUM-07 / LOW-04: end-to-end messaging completion and RabbitMQ ownership split -> `complete-messaging-backed-orchestration` and `add-local-rabbitmq-messaging-infrastructure`.
- HIGH-03 / HIGH-04 / MEDIUM-01 / LOW-02 / LOW-05: terminal evidence, rejection path, approval governance, audit correlation -> `enforce-execution-evidence-and-approval-governance`.
- HIGH-06 / MEDIUM-02: cancellation, timeout enforcement, missing-response reconciliation -> `enforce-runtime-cancellation-and-reconciliation`.
- MEDIUM-04 / MEDIUM-05 / LOW-06: sensitive data, special-path Inbox idempotency, Inbox retention -> `enforce-messaging-data-safety-and-inbox-retention`.
- Hermes actual-runtime homologation remains follow-up evidence in `add-hermes-runtime-homologation-environment`; unverified capabilities remain disabled.
- LOW-01: broader observability remains owned by `add-control-plane-observability`; this change only supplies instrumentation points.
- LOW-03: the recording adapter double moves to tests in `enforce-fail-closed-runtime-dispatch`.

Task 2.1 remains checked for the narrow state-machine behavior, but concurrency-safe transitions are not claimed by this change and are owned by `enforce-concurrency-safe-execution-state`. Tasks 2.3, 2.4, 4.4, 6.1, 6.2, 6.11, 6.12, 7.1-7.4, and 8.2 remain supported by the baseline implementation and tests.

## Focused-change ownership of unchecked tasks

The following unchecked tasks are implementation work rehomed to focused changes. They remain unchecked here and must not be treated as completed by this change.

- `1.3` Capability authorization -> `enforce-trusted-execution-authorization`.
- `1.4` Timeout and cancellation semantics -> `enforce-runtime-cancellation-and-reconciliation`, with authorization from `enforce-trusted-execution-authorization`.
- `2.2` Validated status reporting and idempotent duplicate reports -> `enforce-concurrency-safe-execution-state` (sequence/idempotency), `complete-messaging-backed-orchestration` (consumer identity/attempt validation), and `enforce-execution-evidence-and-approval-governance` (terminal evidence).
- `3.1` Approval/clarification round-trip -> `enforce-execution-evidence-and-approval-governance` (application response path), `enforce-trusted-execution-authorization` (decision authorization), and `add-hermes-runtime-homologation-environment` (actual runtime support).
- `3.2` Self-approval and uncorrelated approval handling -> `enforce-execution-evidence-and-approval-governance` and `enforce-trusted-execution-authorization`.
- `4.1` Orchestration interface and first adapter -> `enforce-fail-closed-runtime-dispatch` (fail-closed boundary) and `add-hermes-runtime-homologation-environment` (real adapter).
- `4.2` Event correlation, duplicate/delayed processing, and lost-delivery reconciliation -> `enforce-concurrency-safe-execution-state`, `complete-messaging-backed-orchestration`, and `enforce-runtime-cancellation-and-reconciliation`.
- `4.3` Session creation, activation, resumption, and recovery -> `complete-messaging-backed-orchestration` (runtime reference/command path), `enforce-runtime-cancellation-and-reconciliation` (restart/reconstruction), and `add-hermes-runtime-homologation-environment` (actual runtime restart behavior).
- `5.1` Hermes protocol homologation -> `add-hermes-runtime-homologation-environment`, with fail-closed baseline behavior from `enforce-fail-closed-runtime-dispatch`.
- `6.3` Transactional Outbox completion -> `complete-messaging-backed-orchestration` (application wiring) and `add-local-rabbitmq-messaging-infrastructure` (real broker confirmation, concurrency, retention/cleanup, backlog, recovery).
- `6.4` Transactional Inbox and idempotent consumers -> `complete-messaging-backed-orchestration` (single-transaction handler), `enforce-concurrency-safe-execution-state` (Inbox concurrency), `add-local-rabbitmq-messaging-infrastructure` (real-broker delivery), and `enforce-messaging-data-safety-and-inbox-retention` (special paths).
- `6.5` Durable RabbitMQ topology, confirms, acknowledgements, retry, and dead-letter configuration -> `add-local-rabbitmq-messaging-infrastructure`.
- `6.6` Correlation, causation, and ordering -> `enforce-concurrency-safe-execution-state` (sequence/ordering) and `complete-messaging-backed-orchestration` (event path).
- `6.7` Execution recovery and reconciliation -> `enforce-runtime-cancellation-and-reconciliation` (missing responses/uncertainty) and `add-local-rabbitmq-messaging-infrastructure` (pending Outbox/dead-letter recovery).
- `6.8` Messaging authorization and security -> `enforce-trusted-execution-authorization` (fail-closed producer/consumer authorization) and `add-local-rabbitmq-messaging-infrastructure` (credentials/network isolation).
- `6.9` Messaging observability -> `add-control-plane-observability` for standardized telemetry, with broker visibility and correlation evidence supplied by `add-local-rabbitmq-messaging-infrastructure` and `complete-messaging-backed-orchestration`. This task is not claimed complete by the orchestration baseline.
- `6.10` Hermes adapter translation through the messaging layer -> `enforce-fail-closed-runtime-dispatch` (fail-closed baseline), `complete-messaging-backed-orchestration` (end-to-end flow), and `add-hermes-runtime-homologation-environment` (actual runtime translation).
- `8.1` Cross-cutting automated tests -> distributed across all focused changes by category; the orchestration baseline may verify only its own implemented baseline tests and cannot claim the deferred authorization, concurrency, approval, cancellation, RabbitMQ, reconciliation, recovery, or Hermes test evidence.

Task `8.1` remains unchecked here even after all focused changes pass; its cross-change acceptance evidence belongs to the focused changes and the final orchestration archive review.
