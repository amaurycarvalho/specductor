# messaging-infrastructure Specification

## Purpose

Defines the Control Plane-owned asynchronous messaging architecture: the platform messaging contract, message envelope and schema versioning, RabbitMQ as the initial broker implementation, Transactional Outbox and Inbox, at-least-once delivery, retries and dead-letter handling, correlation, reconciliation, security boundaries, and the broker abstraction.

## Requirements

### Requirement: Dedicated broker with authoritative state separation

The platform SHALL use a dedicated asynchronous message broker for reliable transport and SHALL keep PostgreSQL as the authoritative source of platform state, so the broker never becomes the authoritative owner of business lifecycle, authorization, or execution state.

#### Scenario: Reconstructing state from PostgreSQL

- **WHEN** the broker is unavailable or its retained messages are lost
- **THEN** the Control Plane reconstructs authoritative execution state from PostgreSQL and resumes messaging when the broker returns

#### Scenario: Broker does not own lifecycle

- **WHEN** a message indicates a lifecycle or governance outcome
- **THEN** the Control Plane evaluates it against its own persisted state and policies rather than treating the broker or the message as the authority

### Requirement: Platform-owned versioned messaging contract

The platform SHALL define its own versioned message contract independent of RabbitMQ implementation details, and SHALL distinguish commands, events, and responses.

#### Scenario: Classifying a message

- **WHEN** the platform defines a message
- **THEN** it classifies it as a command requesting an operation, an event notifying a platform-relevant occurrence, or a response associated with a command

#### Scenario: Domain names are not transport names

- **WHEN** a platform-level message type such as `execution.requested` or `workspace.provisioning.completed` is published
- **THEN** its mapping to exchanges, routing keys, and queues remains an infrastructure concern rather than a domain concept

### Requirement: Standard message envelope

The platform SHALL carry every message in a standard envelope independent of RabbitMQ metadata. Mandatory fields are `message_id`, `message_type`, `schema_version`, `occurred_at`, `producer`, and `payload`; conditional fields are `published_at`, `correlation_id`, `causation_id`, `execution_id`, `project_id`, `repository_id`, and `actor_context` when applicable.

#### Scenario: Referencing rather than duplicating state

- **WHEN** a message relates to persisted project or execution state
- **THEN** it carries the relevant identifiers and references rather than duplicating authoritative records

#### Scenario: Excluding sensitive data

- **WHEN** a message is composed
- **THEN** its payload does not contain secrets, unrestricted credentials, or sensitive execution data

### Requirement: Actor context in the message envelope

When an operation requires attribution, the envelope SHALL carry the originating actor context by composing the shared `ActorContext` value object from the `actor-identity` contract rather than defining a second actor envelope, and SHALL preserve correlation, causation, execution, project, and repository identifiers alongside it.

#### Scenario: Carrying actor context for attribution

- **WHEN** a message carries an operation that requires attribution
- **THEN** its envelope carries the shared `ActorContext` value object along with the correlation, causation, execution, project, and repository identifiers

#### Scenario: Single actor identity model

- **WHEN** the orchestration envelope represents an actor
- **THEN** it reuses the shared `ActorContext` contract and does not introduce a second, independently evolving actor-envelope model

#### Scenario: Actor context versioning compatibility

- **WHEN** the actor context is embedded in an envelope
- **THEN** it is versioned with the envelope `schema_version` and evolves under the same major-version compatibility rules as the rest of the envelope

#### Scenario: Receiving actor context is not authentication

- **WHEN** a consumer receives an envelope containing an actor context
- **THEN** it does not treat the actor context as proof of identity or authorization and relies on trusted Control Plane boundaries for identity establishment and authorization

### Requirement: Message schema versioning and compatibility

The platform SHALL version message schemas and SHALL maintain backward compatibility within a major version so that independently deployed producers and consumers need not upgrade simultaneously.

#### Scenario: Backward-compatible change

- **WHEN** a field is added to a message schema within the same major version
- **THEN** existing consumers continue to process the message without failure

#### Scenario: Unsupported schema version

- **WHEN** a consumer receives a message with an unsupported major schema version
- **THEN** it does not silently process the message as a supported version and records the incompatibility for operator handling

### Requirement: Transactional Outbox for publication

The platform SHALL publish messages associated with a PostgreSQL state change through a Transactional Outbox, committing the business state change and the Outbox record atomically and marking the record published only after broker confirmation.

#### Scenario: Atomic state change and publication intent

- **WHEN** a Control Plane operation persists business state and must publish a message
- **THEN** it inserts the Outbox record in the same transaction as the business state change so both commit or both roll back

#### Scenario: Publication confirmation before completion

- **WHEN** the Outbox publisher sends a message to RabbitMQ
- **THEN** it marks the Outbox record published only after receiving the required publisher confirmation

#### Scenario: Recovery of unpublished records

- **WHEN** the Outbox publisher is interrupted before confirming publication
- **THEN** it later retries the unpublished record without losing the message

### Requirement: Publication reliability and retention

The Outbox publisher SHALL record publication attempts, apply bounded retry and backoff, tolerate concurrent publishers and duplicate publication, represent failed publication explicitly, and support Inbox-independent retention, cleanup, and operational visibility of pending messages.

#### Scenario: Inspecting a publication backlog

- **WHEN** messages cannot be published because the broker is unavailable
- **THEN** operators can observe the pending Outbox backlog with its publication attempts and failure state

#### Scenario: Duplicate publication tolerated

- **WHEN** the same Outbox record is published more than once
- **THEN** idempotent consumers converge to the same state without duplicating business effects

### Requirement: Transactional Inbox and idempotent consumption

The platform SHALL make message consumption idempotent and, where a message causes a PostgreSQL state transition, SHALL commit the Inbox record and the corresponding database changes atomically before acknowledging the delivery.

#### Scenario: Recording and applying a new message

- **WHEN** a consumer receives a message it has not processed
- **THEN** it records the message identifier and applies the state change in one transaction and acknowledges only after the transaction commits

#### Scenario: Duplicate delivery after interrupted acknowledgement

- **WHEN** a message is delivered again after its business effects committed but its acknowledgement was interrupted
- **THEN** the consumer detects the existing Inbox record and does not repeat the business operation

#### Scenario: Failure before commit

- **WHEN** consumer processing fails before the transaction commits
- **THEN** the message remains eligible for redelivery and no partial business effect is retained

### Requirement: Durable handoff for asynchronous audit and post-commit obligations

Orchestration SHALL own the durable asynchronous handoff for required audit events and for post-commit cleanup or revocation obligations produced by other capabilities, SHALL ensure such obligations are not lost between a PostgreSQL state change and asynchronous publication or dispatch, and SHALL provide recovery, bounded retries, idempotent handling, and reconciliation for them.

#### Scenario: Audit event crosses an asynchronous boundary

- **WHEN** a state change requires an audit event that is published asynchronously
- **THEN** the audit intent is committed with the state change through the Outbox and published after commit, and a crash before publication does not lose it

#### Scenario: Post-commit cleanup obligation

- **WHEN** another capability commits a state transition that requires asynchronous cleanup or revocation
- **THEN** the obligation is committed through the durable handoff and dispatched after commit, and a crash or unavailable broker does not lose it

#### Scenario: Correlation across asynchronous audit processing

- **WHEN** an audit event is processed asynchronously
- **THEN** its correlation and causation relationships are preserved across the handoff and duplicate delivery is handled idempotently

#### Scenario: No exactly-once claim for audit

- **WHEN** asynchronous audit delivery guarantees are described
- **THEN** they are stated as at-least-once with idempotent handling rather than exactly-once, with PostgreSQL authoritative and RabbitMQ as transport

### Requirement: External effects use identifiers and reconciliation

For effects on external systems that cannot be atomic with a PostgreSQL transaction, the platform SHALL use stable operation identifiers, idempotent commands where supported, execution state checks, and reconciliation to handle uncertain outcomes.

#### Scenario: Uncertain external outcome

- **WHEN** an external operation such as a Hermes or GitHub call fails or times out with an unknown result
- **THEN** the platform does not assume the operation had no effect and reconciles the actual outcome using its operation identifiers and current state

### Requirement: At-least-once delivery with explicit guarantees

The platform SHALL provide at-least-once delivery with idempotent consumers and SHALL NOT claim end-to-end exactly-once execution across PostgreSQL, RabbitMQ, Hermes, GitHub, and execution containers, using publisher confirms and consumer acknowledgements appropriately.

#### Scenario: Declared guarantee

- **WHEN** the platform describes its delivery guarantee
- **THEN** it states at-least-once delivery with idempotent consumers rather than exactly-once execution

### Requirement: Bounded retry and dead-letter handling

The platform SHALL use durable exchanges and queues and persistent messages where reliability requires them, bound retries, distinguish transient from permanent failures, and route exhausted or poison messages to a dead-letter queue that is visible to operators.

#### Scenario: Exhausted retries

- **WHEN** a message repeatedly fails processing beyond the configured bounded attempts
- **THEN** it is dead-lettered instead of retried indefinitely

#### Scenario: Dead-lettered message visibility

- **WHEN** a message is dead-lettered
- **THEN** operators can observe it and its reprocessing requires explicit authorization and satisfies idempotency rules

#### Scenario: Broker restart recovery

- **WHEN** the broker or a consumer restarts
- **THEN** durable queues and persistent messages support recovery without silent message loss

### Requirement: Ordering, correlation, and causation

The platform SHALL NOT assume global ordering, SHALL define any required ordering scope per execution or aggregate, and SHALL use correlation, causation, execution identity, and sequence information where needed to detect stale, duplicated, or out-of-order messages.

#### Scenario: Out-of-order or stale message

- **WHEN** a message arrives out of order or stale for a given execution
- **THEN** the Control Plane detects it using correlation and sequence information and does not apply an incorrect transition

### Requirement: Execution recovery and reconciliation

The Control Plane SHALL be able to reconstruct and reconcile platform state from PostgreSQL when the broker, Hermes, or the Hermes adapter restarts or when messages are delayed, duplicated, or lost, and SHALL identify executions persisted but not dispatched, unacknowledged commands, stale executions, missing responses, retries or manual interventions, and dead-lettered messages.

#### Scenario: Recovering after broker unavailability

- **WHEN** the broker was unavailable while execution state was persisted
- **THEN** reconciliation identifies undispatched executions and the Outbox publishes them after the broker returns

#### Scenario: Missing expected response

- **WHEN** an expected response or event does not arrive within its expected window
- **THEN** reconciliation records the gap and drives retry, re-dispatch, or manual intervention without relying on broker retention as history

### Requirement: Messaging authorization and security boundaries

The platform SHALL require the producer to be authorized to publish and the consumer to validate each message against current platform state and applicable policy, SHALL NOT let a message grant permissions or approvals, and SHALL use least-privilege broker credentials and internal-only broker interfaces.

#### Scenario: Message cannot grant permission

- **WHEN** a message asserts a capability, approval, or authorization the Control Plane has not granted
- **THEN** the Control Plane does not treat the message as granting it and records the attempt

#### Scenario: Least-privilege broker access

- **WHEN** platform components connect to the broker
- **THEN** each uses scoped credentials and permissions rather than a single unrestricted broker account

#### Scenario: Restricted broker exposure

- **WHEN** the initial deployment is configured
- **THEN** the broker's messaging and management interfaces remain on the internal platform network and are not exposed publicly by default

#### Scenario: Missing producer or consumer decision

- **WHEN** a producer or consumer has no trusted authorization policy configured
- **THEN** publication or consumption fails closed

#### Scenario: Trusted service identity

- **WHEN** a platform component publishes or consumes a message
- **THEN** its authenticated internal service identity and permitted message operations are validated independently of any actor identity in the payload

#### Scenario: Message payload cannot grant identity or authority

- **WHEN** a message payload supplies or claims a producer, actor, service, capability, approval, or scope
- **THEN** the Control Plane does not treat the payload as establishing identity or authority

### Requirement: Broker abstraction

The platform SHALL define a platform-owned messaging abstraction that encapsulates publication, consumption, acknowledgement, retry handling, message metadata, and connection lifecycle, and SHALL keep RabbitMQ libraries, exchange names, queue names, and AMQP details in the infrastructure and adapter layers.

#### Scenario: Domain independence

- **WHEN** the domain or application layer handles a command, event, or response
- **THEN** it depends on the platform messaging abstraction rather than directly on RabbitMQ or AMQP details

#### Scenario: Replacement boundary preserved

- **WHEN** a future broker implementation is considered
- **THEN** it can be introduced behind the platform abstraction without changing the domain model, while the MVP supports only RabbitMQ

### Requirement: Messaging observability

The platform SHALL expose operational observability for broker availability, queue depth, publication failures, consumer processing failures, retry counts, dead-letter volume, Outbox backlog, Inbox processing status, processing latency, stale executions, and reconciliation activity, and SHALL include correlation identifiers in messages and logs without exposing secrets.

#### Scenario: Tracing an execution

- **WHEN** an operator investigates an execution across the Control Plane, RabbitMQ, Hermes adapter, Hermes, and the execution environment
- **THEN** correlation identifiers in messages and logs identify the related activity without revealing secrets

### Requirement: External integrations communicate through the messaging layer

The Control Plane SHALL communicate with the Hermes adapter and other asynchronous platform components through its messaging layer, and the adapter SHALL translate between the platform messaging contract and the external system's supported protocol without making the external system a direct broker client without a verified requirement.

#### Scenario: Hermes dispatch path

- **WHEN** the Control Plane dispatches an authorized execution to Hermes
- **THEN** it publishes a platform command that the Hermes adapter consumes, and the adapter translates it into the pinned Hermes protocol

#### Scenario: Hermes event path

- **WHEN** Hermes reports runtime progress or results
- **THEN** the adapter translates them into platform events published through the messaging layer and the Control Plane updates authoritative state in PostgreSQL

#### Scenario: Other asynchronous components

- **WHEN** provisioning, GitHub webhook processing, or auxiliary verification uses asynchronous communication
- **THEN** it uses the same platform messaging contract and does not require synchronous coupling where decoupling and reliability justify messaging

### Requirement: Concurrency-safe Inbox deduplication

Inbox deduplication SHALL remain correct when the same message is processed concurrently by independent consumers or transactions, and duplicate delivery SHALL not produce duplicate business effects.

#### Scenario: Concurrent duplicate delivery

- **WHEN** two consumers concurrently process the same message identity
- **THEN** at most one business effect commits and the duplicate is acknowledged or rejected idempotently

#### Scenario: Inbox conflict

- **WHEN** an Inbox insert loses a uniqueness race
- **THEN** the consumer treats the message as already processed and does not repeat the business operation

### Requirement: Single-transaction Inbox handler contract

A message consumer handler that changes persistent state SHALL participate in the same PostgreSQL unit of work as its Inbox record, and the delivery SHALL be acknowledged only after that transaction commits.

#### Scenario: Successful handler

- **WHEN** a handler applies a state change and the Inbox record in one transaction
- **THEN** the transaction commits before the delivery is acknowledged

#### Scenario: Handler failure

- **WHEN** a handler fails before its transaction commits
- **THEN** the business change and Inbox record roll back and the delivery remains eligible for retry

#### Scenario: Handler commits independently

- **WHEN** a handler attempts to commit its own business transaction before the Inbox record commits
- **THEN** the consumer contract rejects that usage rather than acknowledging a split transaction

### Requirement: Explicit application and transport ownership

Application messaging orchestration SHALL own command/event wiring, handler transaction boundaries, and idempotent effects; RabbitMQ infrastructure SHALL own broker connection, topology declarations, confirmations, acknowledgements, retries, and reconnection.

#### Scenario: Responsibility review

- **WHEN** messaging responsibilities are inspected
- **THEN** application code depends on the platform broker abstraction and RabbitMQ details remain in infrastructure

#### Scenario: RabbitMQ deferred

- **WHEN** the real RabbitMQ adapter is not implemented in this change
- **THEN** the platform does not claim RabbitMQ-backed reliability and the RabbitMQ integration is tracked by a separate focused change

### Requirement: Schema-validated and minimized message payloads

The platform SHALL validate message and runtime event payloads against permitted schemas, allowlist permitted fields, and minimize persisted data before applying redaction or persistence.

#### Scenario: Unpermitted field

- **WHEN** a message or runtime event contains a field outside the permitted schema
- **THEN** the field is rejected or removed before persistence or logging

#### Scenario: Data minimization

- **WHEN** a permitted field is not needed for execution, audit, or diagnostics
- **THEN** the platform does not persist it

### Requirement: Sensitive-data redaction for messages and events

The platform SHALL reject or redact known sensitive fields and defined sensitive value patterns in permitted payloads, and SHALL document that heuristic value detection cannot guarantee detection of every secret.

#### Scenario: Known sensitive field

- **WHEN** a permitted payload contains a known sensitive field
- **THEN** the value is rejected or redacted before persistence or logging

#### Scenario: Defined sensitive value pattern

- **WHEN** a payload value matches a defined sensitive-value pattern
- **THEN** the value is rejected or redacted according to policy

#### Scenario: Redaction limits

- **WHEN** redaction cannot reliably classify a value
- **THEN** the platform does not claim comprehensive secret detection and follows the documented safe handling rule

### Requirement: Consistent audit and diagnostic redaction

Redaction applied to message payloads SHALL be consistent with audit metadata and diagnostic persistence so secrets do not reach logs, events, or audit records.

#### Scenario: Diagnostic event persistence

- **WHEN** an unmapped or malformed runtime event is persisted as diagnostic evidence
- **THEN** its payload is redacted under the same policy before storage

### Requirement: Idempotent special-path Inbox delivery

Duplicate delivery of supported, unsupported-schema, and unauthorized messages SHALL be handled idempotently without crashing the consumer or repeating business effects.

#### Scenario: Duplicate unsupported message

- **WHEN** an unsupported-schema message is delivered again
- **THEN** the consumer recognizes the prior handling and does not raise a duplicate-key failure

#### Scenario: Duplicate unauthorized message

- **WHEN** an unauthorized message is delivered again
- **THEN** the consumer records or acknowledges it idempotently and does not process the payload

### Requirement: Inbox retention and cleanup

The platform SHALL define an Inbox retention and cleanup policy that preserves replay protection for the required delivery window and does not delete evidence required by audit or execution history.

#### Scenario: Retention window

- **WHEN** Inbox records are older than the configured retention window
- **THEN** cleanup removes them only after the replay-protection and audit requirements are satisfied

#### Scenario: Cleanup safety

- **WHEN** cleanup runs
- **THEN** it does not remove records that still protect against duplicate business effects or that support required audit evidence
