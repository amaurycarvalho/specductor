# Design

## Context

The foundation makes the Control Plane the owner of execution state and treats Hermes Agent as an initial orchestration integration. This change defines the contract and lifecycle without fixing a transport protocol or making any orchestrator authoritative. It builds on `add-project-registration` and feeds `add-restricted-execution-provisioning`.

This change is the primary owner of the Control Plane–orchestration integration contract, event model, approval exchange, session recovery, and adapter boundary. Other changes reference this contract instead of redefining it.

## Architecture principle

The SpecDuctor Control Plane is the authoritative owner of platform state, governance, authorization, and execution lifecycle. Hermes Agent is an external orchestration runtime responsible for intelligent task planning, agent coordination, and tool orchestration. All interactions between the Control Plane and Hermes occur through a versioned integration contract implemented by a dedicated adapter. Hermes is never the platform's source of truth and never an implicit authorization authority.

The platform must be able to replace Hermes with another orchestration runtime without redesigning the Control Plane's domain model. Hermes-specific concepts and protocols therefore never appear in the domain layer.

## Goals / Non-Goals

**Goals:**

- Define a transport-agnostic, versioned governed execution contract.
- Define execution lifecycle states, transitions, and terminal versus recoverable outcomes.
- Define authorization, timeout, cancellation, status, evidence, approval, and recovery semantics.
- Define how runtime events map to stable platform-level events.
- Keep orchestration integrations replaceable behind a platform-owned adapter interface.

**Non-Goals:**

- Choose a message transport, queue, or API framework.
- Define container provisioning controls, which belong to the provisioning change.
- Implement any specific orchestrator protocol or assume unverified runtime capabilities.
- Make Hermes a permanent platform dependency.

## Responsibilities and boundaries

The Control Plane is responsible for project and repository registration and configuration, execution request creation, authorization and policy enforcement, scheduling and concurrency control, persistent state and transactional consistency, workspace provisioning coordination, orchestration integration through the adapter, timeout/cancellation/recovery/retry policy, governance and approval workflows, GitHub status synchronization, evidence collection and validation, audit and observability, and final delivery and lifecycle decisions. It must recover operational state independently of any Hermes session or runtime availability.

Hermes is responsible for interpreting the authorized objective, planning and decomposing work, coordinating agents and tools, applying the selected SDD workflow, coordinating specification activities through the configured framework, delegating implementation to coding agents (initially OpenCode), managing agent-level interactions, producing results, events, and evidence, and reporting progress, failures, and requests that need external intervention. Hermes operates strictly inside the execution context and capabilities authorized by the Control Plane.

Hermes must not grant itself additional permissions, change governance policy, override execution authorization, approve its own privileged-operation requests, declare delivery complete without Control Plane validation, or become the authoritative owner of project or execution lifecycle state.

## Decisions

### 1. Contract is versioned data, transport is replaceable

The execution contract is a versioned record: execution identity, project and repository, authorized capabilities, input and output references, timeout, cancellation semantics, status channel, evidence references, approval requirements, correlation and tracing identifiers, and recovery policy. A transport adapter carries it. Fixing a transport now was rejected because it would bind the product to one integration.

The platform-level contract is conceptual and does not assume the current Hermes protocol supports this exact envelope. The Hermes adapter translates the platform contract into the protocol of the pinned Hermes version and translates responses back.

### 2. Lifecycle states are explicit and separate

Execution states progress through received, authorized, provisioning, running, succeeded, failed, cancelled, and interrupted, with allowed transitions. These are separate from specification, governance, Git, and delivery states. A Git label or agent message cannot advance the execution state without a Control Plane evaluation.

### 3. Authorization precedes delegation

The Control Plane evaluates the requested work against project policy and the specification lifecycle before issuing a contract. Capabilities are narrowed to the intersection of the request, project policy, and execution needs. Instructions inside a repository cannot expand them.

### 4. Status reports are validated, not trusted

The orchestrator reports status and evidence; the Control Plane validates the report against the contract and current state, rejects invalid transitions, and records the evaluated result. This preserves accountability while allowing autonomous execution.

### 5. Recovery is a recorded decision

Interruptions and failures transition to a recoverable state with evidence. An authorized actor decides to retry, clean up, or abandon; each decision is audited. Silent retries are rejected because they obscure accountability and can repeat unsafe work.

### 6. Dispatch envelope carries the authorized request

The Control Plane submits an authorized execution request containing at least:

| Field | Purpose |
| --- | --- |
| Execution ID | Stable platform identity for the execution |
| Project ID / Repository ID | Ownership and isolation context |
| Workspace reference | The isolated environment coordinated by provisioning |
| Requested operation | The authorized unit of work |
| Objective and specification references | Intent and SDD inputs |
| Authorized capabilities | The exact capabilities and credential references granted |
| Constraints and policies | Timeout, cancellation, approval, and execution policy |
| Approval requirements | Which operations or transitions require human approval |
| Correlation and tracing identifiers | Event correlation, idempotency, and observability |

The envelope is a platform contract; the adapter maps it to the runtime protocol. It never includes capabilities or credentials beyond the Control Plane decision.

### 7. Runtime events map to stable platform-level events

The integration must distinguish three layers and must not expose Hermes-specific event names as mandatory domain concepts:

| Layer | Examples | Owner / treatment |
| --- | --- | --- |
| Transport/protocol events | Connection opened, session created, message delivered, stream closed | Adapter-local; not persisted as domain state |
| Platform execution lifecycle events | Accepted, rejected, activated, progress, completed, failed, timed out, cancelled, interrupted | Mapped by the adapter and evaluated by the Control Plane state machine |
| Business and governance decisions | Approval granted, clarification answered, retry authorized, delivery accepted | Decided and persisted by the Control Plane, never inferred from runtime events |

The adapter maps runtime-specific events into the stable platform event set. An unmapped or unknown runtime event is recorded as diagnostic evidence and does not change lifecycle state.

### 8. Approval and clarification requests are not approvals

When Hermes needs approval, clarification, or an external decision, the exchange is:

1. Hermes reports the request.
2. The adapter forwards it to the Control Plane as a platform-level request.
3. The Control Plane evaluates authorization and governance requirements.
4. A human approval is obtained when policy requires it.
5. The Control Plane persists the decision.
6. The adapter communicates the authorized decision back to Hermes.

An approval request from Hermes is never treated as approval itself, and no self-approval is accepted. Requests that cannot be correlated to an authorized execution are rejected and recorded.

### 9. Session management and recovery are platform-owned

The design defines behavior for session creation, activation, resumption, runtime disconnection, Control Plane restart, Hermes restart, duplicate or delayed events, lost event delivery, cancellation, and timeout. The Control Plane retains enough persistent information to recover or reconcile execution state without relying exclusively on the current Hermes session.

- Events are correlated by execution identity plus attempt identity.
- Event processing is idempotent; duplicate or delayed events converge to the same state.
- Lost delivery is detected by status expectations and reconciled by querying or re-dispatching through the adapter.
- Runtime or Control Plane restarts resume from persisted state, not from in-memory session state.
- Cancellation and timeout are recorded, produce an outcome, and attempt runtime termination; the persisted outcome does not depend on the runtime acknowledging it.

### 10. The Hermes adapter belongs to the integration layer

The Hermes adapter is part of the Control Plane integration layer and implements a platform-owned orchestration interface. It isolates Hermes-specific protocol details, session and runtime management, event translation, dispatch and response mapping, approval and clarification exchanges, and reconnection and recovery. The domain and application layers depend on the platform interface, never on Hermes APIs. Alternative orchestration adapters can implement the same interface in the future.

### 11. Runtime protocol must be verified before implementation

Documentation describing a Hermes capability does not prove that the capability is available and stable in the selected version. Before implementation, the integration must be homologated against a pinned Hermes version. Protocol compatibility, authentication, session behavior, cancellation, approvals, event delivery, and recovery must be verified and recorded as evidence. Unverified capabilities are not assumed by the design or the tasks.

### 12. Technology choices are replaceable integrations

The initial orchestration runtime is Hermes Agent, the initial coding agent is OpenCode, the initial specification framework is OpenSpec (with potential SpecKit and other compatible support), and the initial model provider is DeepSeek. These are replaceable integrations, not permanent architectural dependencies; the Control Plane's domain model and application contracts do not depend directly on their concepts or protocols.

## State model

| State | Meaning | Allowed next states |
| --- | --- | --- |
| received | Request recorded | authorized, rejected |
| authorized | Contract issued | provisioning, cancelled |
| provisioning | Provisioner acquiring environment | running, failed, cancelled |
| running | Work in progress | succeeded, failed, cancelled, interrupted |
| succeeded | Terminal success | none |
| failed | Terminal failure | none |
| cancelled | Terminal cancellation | none |
| interrupted | Recoverable stop | retry (new attempt), cleanup, abandoned |

Runtime events are mapped into transitions of this model. Approval and clarification decisions are governance records and do not bypass these transitions.

## Interfaces and failure behavior

- **Issue contract:** input is an authorized request; output is a bound contract or a rejection with reason.
- **Report status:** input is an identity-bound report; output is an accepted state transition or a rejection.
- **Cancel:** input is an authorized cancellation; output is a recorded request and eventual outcome.
- **Request approval or clarification:** input is a runtime request; output is an authorized decision or a rejection.
- **Reconcile session:** input is persisted execution state and adapter observations; output is a reconciled state or a recorded incident.
- Reports for unknown, expired, or mismatched identities are rejected and recorded. Duplicate reports are idempotent per identity and attempt. Unmapped runtime events are recorded without state change.

## Risks / Trade-offs

- [Too many states too early] → Keep the minimal set above and extend only with a recorded decision.
- [Transport lock-in] → Keep the contract versioned and transport-agnostic; adapters implement delivery.
- [Orchestrator overreach] → Validate every report and preserve Control Plane authority over state, approvals, and completion.
- [Retry loops] → Require an explicit authorized retry decision with a new attempt identity.
- [Unverified protocol assumptions] → Pin the Hermes version and homologate the protocol before implementation.
- [Recovery depends on runtime memory] → Persist state and reconcile through the adapter instead of relying on a live session.

## Migration Plan

1. Introduce the versioned contract record and lifecycle state machine with persistence.
2. Implement authorization, event mapping, and status validation.
3. Implement approval and clarification exchange with persisted governance decisions.
4. Implement session recovery, idempotency, and reconciliation.
5. Homologate the pinned Hermes version, then integrate the first orchestrator adapter behind the platform-owned interface.
6. No data migration is required because no executions exist yet.
