# Spec Delta

## Purpose

Defines the Control Plane governed execution contract, integration contract with an orchestration runtime, lifecycle states, authorization, approvals, cancellation, status, evidence, session recovery, and adapter boundary.

## ADDED Requirements

### Requirement: Execution identity and binding

The Control Plane SHALL assign each delegated execution an identity bound to exactly one project and repository, with references to the authorized request, workspace, and specification.

#### Scenario: Issuing an execution contract

- **WHEN** the Control Plane authorizes a project execution
- **THEN** it issues an execution identity bound to that project, repository, workspace, and specification

### Requirement: Capability authorization

The Control Plane SHALL include in the execution contract only the capabilities and credential references authorized for that execution and project.

#### Scenario: Requesting extra capability

- **WHEN** an orchestrator or agent requests a capability outside the authorized contract
- **THEN** the Control Plane denies the request and records the denial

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
