# execution-lifecycle Specification

## Purpose

Defines the Control Plane governed execution contract, integration contract with an orchestration runtime, lifecycle states, authorization, approvals, cancellation, status, evidence, session recovery, and adapter boundary.

## Requirements

### Requirement: Execution identity and binding

The Control Plane SHALL assign each delegated execution an identity bound to exactly one project and repository, with references to the authorized request, workspace, and specification.

#### Scenario: Issuing an execution contract

- **WHEN** the Control Plane authorizes a project execution
- **THEN** it issues an execution identity bound to that project, repository, workspace, and specification

### Requirement: Capability authorization

The Control Plane SHALL include in the execution contract only the capabilities and credential references authorized by a trusted project and operation policy decision, and SHALL reject requested capabilities that exceed that decision.

#### Scenario: Requesting extra capability

- **WHEN** an orchestrator or agent requests a capability outside the authorized contract
- **THEN** the Control Plane denies the request and records the denial

#### Scenario: Caller-supplied policy

- **WHEN** a caller supplies its own policy or capability claim
- **THEN** the Control Plane ignores it as authorization and uses only the trusted decision

#### Scenario: Narrowing authorized capabilities

- **WHEN** a trusted decision authorizes a capability set
- **THEN** the issued execution contract contains no capability beyond that set

### Requirement: Timeout and cancellation

The execution contract SHALL define an execution-time limit and cancellation semantics, and the Control Plane SHALL record cancellation requests and their resulting outcome.

#### Scenario: Cancelling an execution

- **WHEN** an authorized actor cancels an active execution
- **THEN** the Control Plane records the request, reports a terminal or recoverable outcome, and preserves evidence references

### Requirement: Status reporting and evidence

The Control Plane SHALL record execution status transitions and evidence references reported by the orchestrator and SHALL evaluate reports against the authorized contract.

#### Scenario: Orchestrator reports a result

- **WHEN** an orchestration integration reports an execution result
- **THEN** the Control Plane validates it against the authorized execution and records the evaluated status

### Requirement: Failure and recovery semantics

The Control Plane SHALL record interruptions and failures and SHALL expose a recoverable state for authorized retry, cleanup, or abandonment.

#### Scenario: Interrupted execution

- **WHEN** an execution stops before reaching a terminal state
- **THEN** the Control Plane records the interruption and exposes a recoverable state for authorized review

### Requirement: Distinct lifecycle states

The Control Plane SHALL keep governance, specification, execution, Git, and delivery states distinct with explicit references rather than inferred equivalence.

#### Scenario: Pull request without execution success

- **WHEN** a pull request exists but its execution has not reported a successful governed outcome
- **THEN** the platform does not treat the pull request as proof of execution success

### Requirement: Orchestrator is an integration

The Control Plane SHALL remain the authoritative owner of execution state, and an orchestrator, including Hermes Agent, SHALL report results without owning persistent state.

#### Scenario: Replacing the orchestrator

- **WHEN** a project selects a different orchestrator integration
- **THEN** the Control Plane retains the execution records and lifecycle history independent of the previous orchestrator

### Requirement: Versioned integration contract

The Control Plane SHALL interact with an orchestration runtime through a versioned platform integration contract that does not depend on runtime-specific protocol concepts.

#### Scenario: Evolving the contract

- **WHEN** the platform integration contract changes
- **THEN** the change is versioned and the adapter maps the supported versions without changing the domain model

### Requirement: Execution dispatch envelope

The Control Plane SHALL dispatch an authorized execution request containing the execution identity, project and repository identity, workspace reference, requested operation, objective and specification references, authorized capabilities, constraints and policies, approval requirements, and correlation and tracing identifiers.

#### Scenario: Dispatching an authorized execution

- **WHEN** the Control Plane dispatches an authorized execution
- **THEN** the dispatch contains only the authorized context and capabilities and never more than the Control Plane authorized

### Requirement: Messaging-backed orchestration dispatch

The Control Plane SHALL dispatch authorized executions and receive orchestration events through the platform messaging contract owned by the `messaging-infrastructure` capability, and the Hermes adapter SHALL translate between that contract and the pinned Hermes protocol rather than requiring Hermes to speak RabbitMQ directly.

#### Scenario: Dispatching through the messaging layer

- **WHEN** the Control Plane dispatches an authorized execution to the orchestration integration
- **THEN** it publishes a platform command through the messaging layer and the adapter translates it into the supported Hermes protocol

#### Scenario: Receiving orchestration events through the messaging layer

- **WHEN** the adapter translates a Hermes runtime response into a platform event
- **THEN** the event is published through the messaging layer and the Control Plane evaluates the resulting transition from persisted state

### Requirement: Platform event classification and mapping

The Control Plane SHALL distinguish transport or protocol events, platform execution lifecycle events, and business or governance decisions, and SHALL map runtime-specific events into stable platform-level events rather than exposing runtime event names as domain concepts.

#### Scenario: Receiving a runtime-specific event

- **WHEN** the adapter receives a runtime event that corresponds to an execution lifecycle change
- **THEN** it maps the event into a platform-level event and the Control Plane evaluates the resulting transition

#### Scenario: Receiving an unmapped runtime event

- **WHEN** the adapter receives an event with no stable platform mapping
- **THEN** the Control Plane records it as diagnostic evidence without changing lifecycle state

### Requirement: Approval and clarification handling

The Control Plane SHALL treat an approval or clarification request from the orchestration runtime as a request, SHALL evaluate authorization and governance requirements, SHALL persist the decision, and only then communicate the authorized decision back through the adapter.

#### Scenario: Requesting approval

- **WHEN** the orchestration runtime requests approval for a privileged operation
- **THEN** the Control Plane evaluates and persists the decision and the adapter returns only the authorized decision

#### Scenario: Self-approval attempt

- **WHEN** a runtime request implies or asserts its own approval
- **THEN** the Control Plane does not treat the assertion as approval and requires the configured governance decision

### Requirement: Session management and recovery

The Control Plane SHALL persist enough execution state to recover or reconcile an execution across session creation, activation, resumption, runtime disconnection, Control Plane restart, and orchestration runtime restart without relying exclusively on a live runtime session.

#### Scenario: Recovering after a runtime restart

- **WHEN** the orchestration runtime restarts during an active execution
- **THEN** the Control Plane reconciles the execution from persisted state and records the outcome or a recoverable incident

#### Scenario: Recovering after a Control Plane restart

- **WHEN** the Control Plane restarts
- **THEN** it reconstructs execution state from persistence rather than from in-memory session state

### Requirement: Idempotent and correlated event handling

The Control Plane SHALL correlate events by execution and attempt identity, SHALL process duplicate or delayed events idempotently, and SHALL record lost or missing delivery for reconciliation.

#### Scenario: Receiving a duplicate event

- **WHEN** the Control Plane receives the same event more than once for the same execution and attempt
- **THEN** it converges to the same state without duplicating effects or transitions

### Requirement: Orchestration adapter boundary

The Control Plane SHALL implement orchestration through an adapter that belongs to its integration layer, isolates runtime-specific protocol and session behavior, and implements a platform-owned orchestration interface so the domain layer does not depend on Hermes APIs.

#### Scenario: Replacing the orchestration adapter

- **WHEN** a different orchestration runtime implements the platform interface
- **THEN** the Control Plane replaces the adapter without changing its domain model or execution records

### Requirement: Runtime protocol homologation

The integration SHALL be homologated against a pinned orchestration-runtime version before implementation, verifying protocol compatibility, authentication, session behavior, cancellation, approvals, event delivery, and recovery.

#### Scenario: Unverified capability

- **WHEN** a runtime capability is described only in documentation and not verified against the pinned version
- **THEN** the design does not assume the capability and the integration does not depend on it

### Requirement: Replaceable technology integrations

The Control Plane SHALL treat the orchestration runtime, coding agent, specification framework, and model provider as replaceable integrations and SHALL NOT make Hermes, OpenCode, OpenSpec, or DeepSeek a permanent architectural dependency.

#### Scenario: Changing a replaceable integration

- **WHEN** a project selects an approved alternative for a replaceable integration
- **THEN** the Control Plane preserves its domain model, execution records, and lifecycle history

### Requirement: Sole ownership of execution persistence

The Control Plane SHALL own the persistence of Execution Request and Execution Session records and their lifecycle, and no other capability SHALL maintain a competing execution record.

#### Scenario: Creating an execution

- **WHEN** an authorized execution request is accepted
- **THEN** this capability persists the Execution Request and Execution Session

#### Scenario: No duplicate persistence

- **WHEN** another capability references an execution
- **THEN** it references the canonical execution identifiers without storing a second execution lifecycle

### Requirement: Canonical execution references

An execution record SHALL reference the project, repository identity, association, workspace, and specification by canonical identifier rather than by mutable slug or locator.

#### Scenario: Binding execution context

- **WHEN** the Control Plane creates or dispatches an execution
- **THEN** the record references canonical project, repository, and association identifiers

### Requirement: Project eligibility enforcement

Before accepting or dispatching an execution, the Control Plane SHALL read current project lifecycle and association state and SHALL reject executions that the project state does not permit.

#### Scenario: Suspended project

- **WHEN** a new execution is requested for a `suspended` project
- **THEN** the Control Plane rejects the request

#### Scenario: Archived or removed project

- **WHEN** an execution is requested for an `archived` or `removed` project
- **THEN** the Control Plane rejects it as ineligible for normal execution

#### Scenario: No primary repository

- **WHEN** an operation requires a primary repository and the project has no primary active association
- **THEN** the Control Plane rejects the operation

### Requirement: Actor propagation and execution audit

Execution acceptance, lifecycle transitions, approvals, and eligibility decisions SHALL carry the originating actor context and SHALL be recorded through the audit trail.

#### Scenario: Recording an acceptance decision

- **WHEN** the Control Plane accepts or rejects an execution
- **THEN** it records the decision with the actor context and outcome in the audit trail

#### Scenario: Asynchronous execution work

- **WHEN** an execution operation crosses the messaging layer
- **THEN** the originating actor context travels with it for attribution and later audit

### Requirement: Authorization for every execution operation

Execution request, cancellation, runtime report processing, recovery, reconciliation, approval request, and approval decision SHALL require a trusted authorization decision for the actor, project, operation, and target.

#### Scenario: Cancelling another project's execution

- **WHEN** an actor without project scope attempts to cancel an execution
- **THEN** the Control Plane denies the cancellation and records the denial

#### Scenario: Reporting for an unauthorized project

- **WHEN** a runtime report is not authorized for the execution's project and actor scope
- **THEN** the Control Plane rejects the report without changing state

#### Scenario: Recovery decision

- **WHEN** an actor requests retry, cleanup, or abandonment without authorization
- **THEN** the Control Plane denies the recovery decision and records the denial

### Requirement: Authorization decision validation

The execution application layer SHALL validate that a trusted decision covers the requested actor, project, operation, and target before applying the operation, and SHALL reject missing, mismatched, or expired decisions.

#### Scenario: Mismatched decision

- **WHEN** a decision covers a different actor, project, operation, or target than the request
- **THEN** the application rejects the operation and records the denial

#### Scenario: Missing decision

- **WHEN** no trusted decision is available for an execution operation
- **THEN** the application fails closed and does not mutate execution state

### Requirement: Execution authorization denial audit

Execution authorization denials SHALL be recorded through the audit-trail contract with the actor, correlation identifier, attempted operation, target, and denial outcome.

#### Scenario: Recording a denial

- **WHEN** an execution operation is denied
- **THEN** the audit trail records the denial with the relevant actor and correlation identifiers

### Requirement: Concurrency-safe execution transitions

Every execution state transition SHALL use optimistic concurrency control or an equivalent database-enforced conditional update so that concurrent transitions cannot silently overwrite newer state.

#### Scenario: Concurrent terminal outcomes

- **WHEN** two independent transactions attempt different terminal transitions from the same execution version
- **THEN** at most one transition commits and the other reports a conflict without changing state

#### Scenario: Conflicting update

- **WHEN** an execution update is based on a stale version
- **THEN** the platform rejects it as a conflict and does not apply the transition

### Requirement: Concurrency-safe approval decisions

Approval decisions SHALL be bound to the approval version and SHALL reject concurrent or stale decisions that would overwrite an already resolved approval.

#### Scenario: Concurrent approval decisions

- **WHEN** two actors concurrently grant and reject the same pending approval
- **THEN** only one decision commits and the other is rejected as a conflict or already resolved

#### Scenario: Replayed decision

- **WHEN** a decision is replayed against a resolved approval
- **THEN** the approval remains unchanged and the replay is rejected

### Requirement: Terminal-state immutability

A terminal execution or approval state SHALL NOT be changed by a later transition, including through a direct persistence path.

#### Scenario: Overwriting terminal state

- **WHEN** a transition attempts to replace a terminal execution state with another state
- **THEN** the operation is rejected and the terminal record is unchanged

### Requirement: Unique and sequence-safe execution events

Execution events SHALL have a unique sequence within an execution attempt, every state-changing runtime event SHALL carry a meaningful ordering mechanism, and every durable event processing path SHALL record its message identity before acknowledging it.

#### Scenario: Duplicate sequence

- **WHEN** two events use the same execution, attempt, and sequence
- **THEN** the database rejects the duplicate sequence and state remains consistent

#### Scenario: State-changing event without ordering

- **WHEN** a state-changing runtime event has no meaningful sequence or equivalent ordering mechanism
- **THEN** it is rejected rather than allowed to bypass state-ordering checks

#### Scenario: Diagnostic event without sequence

- **WHEN** a diagnostic event has no runtime sequence number
- **THEN** message identity deduplicates it and it cannot change lifecycle state or bypass state-ordering protections

### Requirement: Canonical execution binding integrity

An execution SHALL reference a project, repository, and association that belong together, and PostgreSQL SHALL enforce the binding rather than relying only on application validation.

#### Scenario: Mismatched binding

- **WHEN** an execution is written with an association that does not belong to the stated project and repository
- **THEN** the database rejects the binding

### Requirement: Runtime adapters fail closed before homologation

An orchestration adapter SHALL NOT report a successful dispatch, simulated runtime reference, or execution acceptance for a runtime capability that has not been homologated.

#### Scenario: Unverified dispatch capability

- **WHEN** dispatch is attempted through an adapter whose runtime dispatch capability is unverified
- **THEN** the adapter fails explicitly without returning an accepted result or fabricated runtime reference

#### Scenario: Translation-only adapter

- **WHEN** an adapter is operating in translation-only mode
- **THEN** it translates the platform contract without claiming runtime acceptance or completion

### Requirement: Runtime capability gating

Runtime capabilities SHALL be enabled only when the homologation record marks them verified for the pinned runtime version, and all other capabilities SHALL remain disabled.

#### Scenario: Verified capability

- **WHEN** a capability is verified with evidence for the pinned runtime
- **THEN** the adapter may use that capability

#### Scenario: Unsupported capability

- **WHEN** dispatch, cancellation, approval, event delivery, or recovery is requested for an unverified capability
- **THEN** the adapter reports an explicit unsupported-capability error and the Control Plane records the failure

### Requirement: No simulated runtime success

Adapter tests SHALL NOT treat a fabricated or in-memory acceptance as evidence of runtime success.

#### Scenario: Test double isolation

- **WHEN** a recording or simulated adapter is used
- **THEN** it is confined to tests and is not available as a production adapter implementation

#### Scenario: Homologation evidence

- **WHEN** a capability is claimed as supported
- **THEN** the claim is backed by actual runtime evidence, not a simulated adapter result

### Requirement: Executable orchestration command path

The Control Plane SHALL deliver authorized execution commands from the Outbox through the messaging layer to a command consumer that validates authorization and invokes the platform orchestration adapter.

#### Scenario: Dispatching through the command path

- **WHEN** an authorized execution command is committed and published
- **THEN** a command consumer receives it, revalidates authorization, and invokes the orchestration adapter

#### Scenario: Runtime acceptance

- **WHEN** the adapter returns a runtime reference
- **THEN** the Control Plane persists it with the execution session before later status or cancellation operations

#### Scenario: Adapter failure

- **WHEN** the adapter rejects or fails the dispatch
- **THEN** the execution does not record false acceptance or completion

### Requirement: Executable orchestration event path

The Control Plane SHALL deliver runtime events from the adapter through the messaging layer and process them through the Inbox before applying authoritative execution state changes.

#### Scenario: Event consumed through Inbox

- **WHEN** the adapter publishes a runtime event
- **THEN** an Inbox consumer records the message identity and applies the validated execution transition in one transaction

#### Scenario: Duplicate event

- **WHEN** the same message identity is delivered again
- **THEN** the consumer does not repeat the execution update or audit effect

#### Scenario: Event before dispatch completion

- **WHEN** a runtime event arrives for an execution that has no persisted runtime reference or matching attempt
- **THEN** the event is rejected or recorded as diagnostic without an incorrect transition

### Requirement: End-to-end messaging responsibility boundary

The orchestration application layer SHALL own command/event wiring, transaction boundaries, authorization revalidation, and state updates; the messaging transport SHALL own broker-specific publication, delivery, acknowledgement, retry, and reconnection.

#### Scenario: Replacing the transport

- **WHEN** the messaging transport is replaced with another implementation of the broker abstraction
- **THEN** the orchestration command and event contracts remain unchanged

#### Scenario: No direct runtime broker access

- **WHEN** the orchestration runtime communicates with the Control Plane
- **THEN** it does so through the adapter and messaging layer rather than a direct RabbitMQ or PostgreSQL dependency

### Requirement: Terminal execution evidence

Successful and failed terminal execution outcomes SHALL require validated evidence correlated with the execution, attempt, governed operation, and runtime report.

#### Scenario: Successful completion with evidence

- **WHEN** a runtime reports successful completion with valid correlated evidence
- **THEN** the Control Plane records the governed success outcome and evidence references

#### Scenario: Completion without evidence

- **WHEN** a runtime reports success without valid correlated evidence
- **THEN** the Control Plane rejects the terminal transition and does not record success

#### Scenario: Failure evidence

- **WHEN** a runtime reports failure with valid correlated evidence
- **THEN** the Control Plane records the governed failure outcome and evidence

### Requirement: Runtime rejection after authorization

A runtime rejection after authorization SHALL transition the execution to an explicit governed failure or recoverable state rather than leaving it stranded in a non-terminal state.

#### Scenario: Rejection after dispatch

- **WHEN** the runtime rejects an authorized execution
- **THEN** the Control Plane records the rejection and moves the execution to the defined failure state

#### Scenario: Received state persistence

- **WHEN** an execution request is accepted for authorization
- **THEN** the received state is persisted so rejection can be represented without relying on an unpersisted state

### Requirement: Approval lifecycle and binding

An approval SHALL be bound to an execution, attempt, and governed operation, and SHALL follow a defined pending, granted, or rejected lifecycle before the governed operation proceeds.

#### Scenario: Approval required

- **WHEN** a governed operation requires approval and no valid approval exists
- **THEN** the operation does not proceed

#### Scenario: Approval for a terminal execution

- **WHEN** an approval decision is attempted for a terminal or otherwise ineligible execution
- **THEN** the decision is rejected

#### Scenario: Runtime request is not approval

- **WHEN** an orchestration runtime requests approval or clarification
- **THEN** the Control Plane records a pending request and does not treat the request as an approval

#### Scenario: Authorized response

- **WHEN** an authorized human decision is persisted
- **THEN** only the authorized decision is communicated back through the orchestration interface

### Requirement: Approval decision integrity

The Control Plane SHALL reject self-approval, replayed decisions, fabricated decisions, and decisions not correlated with the pending approval, without changing the resolved approval.

#### Scenario: Self-approval

- **WHEN** the runtime or requesting actor attempts to approve its own request
- **THEN** the decision is rejected and audited

#### Scenario: Replayed decision

- **WHEN** a decision is replayed against a resolved approval
- **THEN** the approval remains unchanged and the replay is rejected

#### Scenario: Uncorrelated decision

- **WHEN** an approval decision cannot be correlated with a pending approval for the execution and operation
- **THEN** the decision is rejected and recorded

### Requirement: Execution audit correlation and entity typing

Execution acceptance, lifecycle, approval, eligibility, and denial audit records SHALL carry the execution correlation identifier and the correct entity type and identity.

#### Scenario: Approval audit correlation

- **WHEN** an approval decision is recorded
- **THEN** its audit record carries the execution correlation identifier

#### Scenario: Eligibility denial audit

- **WHEN** an execution is denied because the project is ineligible
- **THEN** the audit record identifies the correct entity rather than mislabeling a project as an execution

### Requirement: Durable authorized cancellation

An authorized cancellation SHALL create a durable cancellation command and produce a recorded Control Plane outcome that does not depend on the runtime acknowledging the request.

#### Scenario: Cancellation requested

- **WHEN** an authorized actor cancels an active execution
- **THEN** the Control Plane records the request and enqueues a runtime cancellation command

#### Scenario: Runtime acknowledges cancellation

- **WHEN** the runtime reports cancellation or termination
- **THEN** the Control Plane records the observed outcome and preserves evidence

#### Scenario: Runtime does not cooperate

- **WHEN** the runtime does not terminate promptly
- **THEN** the Control Plane still records its own terminal or recoverable outcome without waiting indefinitely

### Requirement: Timeout enforcement

The Control Plane SHALL evaluate execution time limits and SHALL produce a recorded timeout outcome under Control Plane authority.

#### Scenario: Execution exceeds its limit

- **WHEN** an active execution exceeds its authorized time limit
- **THEN** the Control Plane records the timeout and initiates the defined termination or recoverable outcome

#### Scenario: Runtime timeout report

- **WHEN** a runtime reports a timeout
- **THEN** the Control Plane validates the report and records the governed outcome rather than trusting the runtime claim alone

### Requirement: Missing-response detection

Reconciliation SHALL detect executions that have not produced an expected runtime response or progress indication within their defined window.

#### Scenario: Missing response

- **WHEN** an execution has no expected response or progress within its window
- **THEN** reconciliation records the gap and drives retry, re-dispatch, or manual intervention

#### Scenario: Existing session is insufficient

- **WHEN** an execution has a persisted session but no expected runtime progress
- **THEN** reconciliation still identifies the missing response rather than treating the session as proof of progress

### Requirement: Uncertain outcome reconciliation

Reconciliation SHALL identify executions with uncertain outcomes after communication failure, runtime restart, or lost acknowledgement and SHALL derive the next action from persisted state.

#### Scenario: Uncertain external outcome

- **WHEN** a runtime call fails with an unknown result
- **THEN** the Control Plane does not assume no effect and reconciles using persisted operation identifiers and current state

#### Scenario: Recovery decision

- **WHEN** reconciliation finds an interrupted or uncertain execution
- **THEN** it exposes an authorized retry, cleanup, abandonment, or manual-intervention outcome

#### Scenario: Control Plane restart

- **WHEN** the Control Plane restarts during an active execution
- **THEN** it reconstructs execution and session state from PostgreSQL and resumes reconciliation without relying on a live runtime session
