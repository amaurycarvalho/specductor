# Design

## Context

The foundation makes the Control Plane the owner of execution state and treats Hermes Agent as an initial orchestration integration. This change defines the contract and lifecycle, adopts RabbitMQ as the initial asynchronous message broker for the MVP, and keeps any orchestrator from becoming authoritative. It builds on `add-project-registration` and feeds `add-restricted-execution-provisioning`.

This change is the primary owner of the Control Plane–orchestration integration contract, event model, approval exchange, session recovery, adapter boundary, and the platform-owned messaging architecture. It is also the sole owner of Execution Request and Execution Session persistence and lifecycle. Other changes reference these contracts instead of redefining them.

It consumes project, repository, and association references from `add-project-registration`, resolves pinned execution profiles through `add-configuration-profile-registry`, uses the shared actor context from `add-actor-identity-contract`, and records lifecycle and governance events through `add-audit-trail`. Project lifecycle state remains owned by `add-project-registration`; this change only reads it to enforce eligibility.

The messaging architecture is part of the initial MVP design, not a future enhancement. RabbitMQ is the initial broker implementation, deployed as an independent service through Docker Compose, while PostgreSQL remains the authoritative source of platform state.

## Architecture principle

The SpecDuctor Control Plane is the authoritative owner of platform state, governance, authorization, and execution lifecycle. Hermes Agent is an external orchestration runtime responsible for intelligent task planning, agent coordination, and tool orchestration. All interactions between the Control Plane and Hermes occur through a versioned integration contract implemented by a dedicated adapter. Hermes is never the platform's source of truth and never an implicit authorization authority.

The platform must be able to replace Hermes with another orchestration runtime without redesigning the Control Plane's domain model. Hermes-specific concepts and protocols therefore never appear in the domain layer.

## Goals / Non-Goals

**Goals:**

- Define a versioned governed execution contract and a platform-owned messaging contract.
- Define execution lifecycle states, transitions, and terminal versus recoverable outcomes.
- Define authorization, timeout, cancellation, status, evidence, approval, and recovery semantics.
- Define how runtime events map to stable platform-level events.
- Define RabbitMQ as the initial broker implementation behind a broker-independent messaging abstraction.
- Define reliable publication and consumption using the Transactional Outbox and Inbox patterns.
- Keep orchestration integrations replaceable behind a platform-owned adapter interface.

**Non-Goals:**

- Implement the messaging integration, RabbitMQ configuration, Outbox or Inbox workers, or database tables; this change specifies them only.
- Introduce Kafka, NATS, Kubernetes, broker clustering, quorum queues, federation, or multi-region messaging for the MVP.
- Promise end-to-end exactly-once execution across PostgreSQL, RabbitMQ, Hermes, GitHub, and execution containers.
- Make RabbitMQ a domain-level dependency or the authoritative owner of platform state.
- Make Hermes a direct RabbitMQ client without a demonstrated and verified requirement.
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

## Messaging infrastructure

This section defines the platform-owned messaging architecture. The normative requirements live in the `messaging-infrastructure` delta; the design below explains how the pieces fit and how other platform components use them.

### 13. A dedicated broker separates transport from authoritative state

The platform adopts a dedicated asynchronous message broker as infrastructure. RabbitMQ is the initial implementation, running as an independent service in the Docker Compose profile. The three responsibilities stay separate:

- **PostgreSQL is the authoritative state store** for projects, repositories, execution requests and sessions, lifecycle and governance state, authorization decisions, approvals, message publication and consumption records, execution history, audit, and reconciliation metadata.
- **RabbitMQ transports messages.** It routes, stores, and delivers messages and provides acknowledgements, publisher confirms, retry, and dead-letter handling. It does not own business lifecycle, authorization, or authoritative execution state.
- **The Control Plane coordinates and governs.** It authorizes before dispatching, persists state, manages lifecycle, coordinates publication and consumption, recovers failures, reconciles with external runtimes, and enforces governance and approval policy.

The broker must never become the source of truth. Rebuilding platform state relies on PostgreSQL, not on retained broker messages.

RabbitMQ is not a permanent domain dependency. A platform-owned messaging abstraction in the infrastructure and adapter layers isolates publication, consumption, acknowledgement, retry, message metadata, and connection lifecycle from the domain and application layers. The domain never references RabbitMQ libraries, exchange names, queue names, or AMQP details. The abstraction supports only RabbitMQ for the MVP and preserves a reasonable replacement boundary without speculative multi-broker support.

### 14. The messaging contract is platform-owned and versioned

The platform defines its own message contract independent of RabbitMQ. It distinguishes:

| Kind | Meaning | Examples |
| --- | --- | --- |
| Command | Requests a component to perform an operation | `execution.requested`, `workspace.provisioning.requested`, `workspace.cleanup.requested` |
| Event | Notifies that a platform-relevant occurrence happened | `execution.completed`, `workspace.provisioning.completed`, `github.pull_request.merged` |
| Response | Result or acknowledgement associated with a command when required | command acceptance or rejection correlated to a command identity |

Illustrative platform-level types include, organized by domain:

- Execution: `execution.requested`, `execution.accepted`, `execution.rejected`, `execution.progressed`, `execution.completed`, `execution.failed`, `execution.cancelled`, `execution.timed_out`.
- Approvals: `approval.requested`, `approval.resolved`, `approval.rejected`.
- Workspace provisioning: `workspace.provisioning.requested`, `workspace.provisioning.started`, `workspace.provisioning.completed`, `workspace.provisioning.failed`, `workspace.cleanup.requested`, `workspace.cleanup.completed`.
- GitHub integration: `github.webhook.received`, `github.issue.updated`, `github.pull_request.updated`, `github.pull_request.merged`.

These are domain-level names, not mandatory RabbitMQ routing keys or Hermes event names. The mapping from `message_type` to exchanges, routing keys, and queues is an infrastructure concern described in Decision 17.

### 15. A standard envelope carries references, not authoritative records

Every message carries a platform envelope independent of RabbitMQ metadata. Mandatory for all messages: `message_id`, `message_type`, `schema_version`, `occurred_at`, `producer`, and `payload`. Conditional when applicable: `published_at`, `correlation_id`, `causation_id`, `execution_id`, `project_id`, `repository_id`, and `actor_context`. Identifiers reference authoritative records rather than duplicating them. Payloads never contain secrets, unrestricted credentials, or sensitive execution data.

When an operation requires attribution, the envelope carries the originating actor context by composing the shared `ActorContext` value object defined by the `actor-identity` contract rather than defining a second, independently evolving actor envelope. The actor context is embedded as-is, so there is one actor identity model. The envelope remains a platform contract independent of RabbitMQ, and `actor_context` is versioned together with the envelope `schema_version`. Correlation, causation, execution, project, and repository identifiers are preserved alongside it. Receiving an actor context over the messaging layer does not authenticate the actor and grants no permission: consumers rely on trusted Control Plane boundaries for identity establishment and authorization, and still evaluate policy before acting.

### 16. Schemas evolve compatibly across independently deployed components

Message contracts are versioned with `schema_version`. Within a major version, changes are additive and backward compatible: consumers tolerate unknown fields and producers do not repurpose or remove fields. A breaking change requires a new major version. Consumers that receive an unsupported major version do not process the message as if it were supported; they route it to a dead-letter path and record the incompatibility for operators. Producers and consumers are not assumed to upgrade simultaneously.

### 17. RabbitMQ topology stays minimal for the MVP

The MVP uses a small number of durable topic exchanges: one for commands, one for events, and one dead-letter exchange. Each consumer responsibility has its own durable queue bound to the relevant routing patterns; routing keys are derived from `message_type`. Retry uses bounded redelivery with delay and a bounded attempt count, after which messages move to a dead-letter queue. Queues, exchanges, and messages are durable and persistent where reliability requires it. Clustering, quorum queues, federation, and multi-region messaging are not MVP requirements. Exact exchange, queue, and routing-key names are implementation details, not part of the domain contract.

### 18. Reliable publication uses the Transactional Outbox

To avoid dual-write inconsistency between PostgreSQL and RabbitMQ, a Control Plane operation that changes business state and must publish a message does so atomically:

1. Start a PostgreSQL transaction.
2. Persist the business state change.
3. Insert an Outbox record in the same transaction.
4. Commit.
5. An Outbox publisher retrieves pending records.
6. It publishes the corresponding message to RabbitMQ.
7. It obtains the required publisher confirmation.
8. Only then does it mark the Outbox record as published.

An Outbox record is never marked published before broker confirmation. The publisher supports recovery after interruption and concurrent publishers without losing messages or publishing the same record twice within a single publisher claim. Duplicate publication is tolerated because consumers are idempotent. Publication attempts, backoff, failure state, retention, cleanup, and operational backlog visibility are recorded. PostgreSQL and RabbitMQ do not participate in a single distributed transaction.

### 19. Reliable consumption uses the Transactional Inbox and idempotency

Consumers must be idempotent because RabbitMQ and consumer recovery can deliver a message more than once. When a message results in a PostgreSQL state transition, the consumer uses the Transactional Inbox:

1. Receive the message.
2. Start a PostgreSQL transaction.
3. Check whether the message has already been processed.
4. If new, record its message identifier.
5. Apply the state transition or operation.
6. Commit.
7. Acknowledge the RabbitMQ delivery.

The Inbox record and the database changes commit atomically. A failure before commit leaves the message eligible for redelivery. A success followed by an interrupted acknowledgement must not repeat the business operation on a later duplicate. The design covers deduplication, idempotency keys, concurrent delivery, consumer crashes, acknowledgement timing, poison messages, and Inbox retention and cleanup.

External effects, such as Hermes sessions or GitHub API calls, cannot be made atomic with a PostgreSQL transaction. The platform therefore uses stable operation identifiers, idempotent commands where the external system supports them, execution state checks, and reconciliation to handle uncertain external outcomes. A failed external call is not assumed to have had no effect.

### 20. Delivery is at-least-once with explicit failure handling

The model is at-least-once delivery with idempotent consumers. End-to-end exactly-once execution across PostgreSQL, RabbitMQ, Hermes, GitHub, and execution containers is not promised. Publisher confirms and manual consumer acknowledgements are used appropriately. Retries are bounded and distinguish transient from permanent failures; uncontrolled retry loops are rejected. Dead-lettered messages are visible to operators, are never silently discarded, and are reprocessed only under explicit authorization and idempotency rules. Broker retention is not a substitute for application-level execution history.

### 21. Ordering, correlation, and recovery are scoped and explicit

Global ordering across all queues and consumers is not assumed. Ordering is relevant only within a defined scope such as a single execution or aggregate. Messages carry execution, correlation, and causation identifiers; sequence information is used where needed to detect stale, duplicated, or out-of-order messages. The Control Plane reconstructs current state from PostgreSQL even when RabbitMQ is unavailable, Hermes or its adapter restarts, a consumer is interrupted, or a message is delayed, duplicated, out of order, or has an uncertain external outcome.

A reconciliation mechanism periodically or operationally identifies:

- executions persisted but not dispatched;
- commands published but not acknowledged by the intended component;
- executions with stale or inconsistent state;
- missing expected responses;
- operations needing retry or manual intervention;
- dead-lettered messages needing investigation.

RabbitMQ facilitates communication and delivery; PostgreSQL remains the basis for determining authoritative execution state.

### 22. Messaging preserves authorization and security boundaries

The producer must be authorized to publish the relevant command or event, and the consumer validates each message against current platform state and applicable policy before acting. A message cannot independently grant permissions or approvals, and approval decisions remain owned by the Control Plane. Project and execution boundaries are preserved, sensitive information is not placed in messages, and broker credentials follow least privilege. Platform components use separate RabbitMQ credentials and permissions where appropriate; a single unrestricted broker account for all services is rejected. RabbitMQ management and messaging interfaces stay on the internal platform network and are not exposed publicly by default. Transport security and credential management requirements, and their implications for future remote deployments, are documented.

### 23. Hermes and other components communicate through the messaging layer

The Control Plane authorizes and persists an execution request, then publishes an execution command through its messaging layer. The Hermes integration consumes the command; the Hermes adapter translates the platform contract into the protocol of the pinned Hermes version; Hermes orchestrates; the adapter translates runtime responses into platform events; the events are published through RabbitMQ; and the Control Plane consumes them and updates authoritative state in PostgreSQL. The adapter owns Hermes-specific protocol, session management, event translation, and runtime communication. Hermes itself is not assumed to communicate through RabbitMQ.

The same messaging layer supports Control Plane to provisioning, provisioning to Control Plane, GitHub webhook processing, and asynchronous verification or auxiliary workers where decoupling and reliability justify it. Synchronous APIs and direct application calls remain appropriate for interactions requiring an immediate response or a transactional operation.

### 24. Messaging is observable

Operators can observe broker availability, queue depth, publication failures, consumer processing failures, retry counts, dead-letter volume, Outbox backlog, Inbox processing status, processing latency, stale executions, and reconciliation activity. Messages and logs carry correlation identifiers so an execution can be traced across the Control Plane, RabbitMQ, Hermes adapter, Hermes, and the execution environment. Secrets and sensitive payload content are not logged. Concrete observability tooling is deferred to implementation; the operational requirements are explicit now.

### 25. This change owns execution persistence and lifecycle

Execution Request and Execution Session are persisted here, not in `add-project-registration`. Project registration defines only the project, repository, and association identifiers and the relationship those records reference. This change owns the execution tables, status transitions, scheduling, dispatch, recovery, reconciliation, and correlation. A second owner of execution persistence is rejected because it would create divergent lifecycle state.

### 26. Project eligibility is enforced before acceptance and dispatch

Before accepting or dispatching an execution, the Control Plane reads current project lifecycle and association state from `add-project-registration` and enforces eligibility:

| Project condition | Execution effect |
| --- | --- |
| `active` | Eligible, subject to other policy |
| `suspended` | New executions rejected; running executions may finish or be cancelled/cleaned up |
| `archived` | New executions rejected |
| `removed` | Not eligible for normal execution |
| No primary active association | Operations requiring a primary repository are rejected |

Eligibility is evaluated at the Control Plane authorization and dispatch boundary, not by Hermes or any orchestrator. The decision is recorded through the audit trail.

### 27. This change owns durable asynchronous handoff, including for audit

Durable asynchronous handoff is owned here through the Transactional Outbox and Inbox described in Decisions 18 and 19. This includes required audit events and post-commit cleanup or revocation obligations produced by other capabilities:

- A required audit event that must cross a PostgreSQL transaction or transport boundary is committed with its state change and an Outbox record, then published after commit, so it is not lost between the state change and asynchronous publication.
- Post-commit cleanup or revocation obligations requested by `add-project-registration` and executed by provisioning use the same durable handoff, so a crash after commit or an unavailable broker does not lose the obligation.

Correlation and causation identifiers are preserved across asynchronous processing. Recovery, bounded retries, idempotent consumption, and reconciliation are this change's responsibility. PostgreSQL remains authoritative and RabbitMQ remains transport; at-least-once delivery with idempotent consumers is provided and exactly-once delivery is not claimed. The audit trail and project registration reference this ownership rather than reimplementing it.

An owning capability persists its obligation through a persistence port implemented by an infrastructure Outbox adapter that joins the owning unit of work and database transaction; it does not open an independent transaction and does not import this orchestration module or a broker library. The Outbox table, publisher, and delivery, retry, recovery, and reconciliation of committed records remain owned by infrastructure and orchestration.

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
- **Publish:** input is a platform message and its envelope; output is a broker confirmation or a recorded publication failure retained in the Outbox.
- **Consume and acknowledge:** input is a broker delivery; output is an idempotent state effect committed with an Inbox record followed by an acknowledgement, or a redelivery after failure.
- Reports for unknown, expired, or mismatched identities are rejected and recorded. Duplicate reports are idempotent per identity and attempt. Unmapped runtime events are recorded without state change. Messages with unsupported major schema versions or repeatedly failing processing are dead-lettered and surfaced to operators rather than silently dropped.

## Risks / Trade-offs

- [Too many states too early] → Keep the minimal set above and extend only with a recorded decision.
- [Transport lock-in] → Keep the contract versioned and transport-agnostic; adapters implement delivery.
- [Orchestrator overreach] → Validate every report and preserve Control Plane authority over state, approvals, and completion.
- [Retry loops] → Require an explicit authorized retry decision with a new attempt identity.
- [Unverified protocol assumptions] → Pin the Hermes version and homologate the protocol before implementation.
- [Recovery depends on runtime memory] → Persist state and reconcile through the adapter instead of relying on a live session.
- [Dual-write inconsistency between PostgreSQL and RabbitMQ] → Commit business state and an Outbox record atomically and mark publication complete only after broker confirmation.
- [Duplicate delivery] → Use idempotent consumers and the Transactional Inbox.
- [Retry storms or silent message loss] → Bound retries, use dead-letter queues, and surface dead-lettered messages to operators.
- [Broker becomes a de facto source of truth] → Reconstruct state from PostgreSQL and treat broker retention as transport, not history.
- [Broker becomes an authorization bypass] → Re-validate messages against platform state and policy; messages never grant permissions.
- [Transport lock-in] → Keep the messaging contract platform-owned and RabbitMQ confined to infrastructure and adapter layers.

## Migration Plan

1. Introduce the versioned contract record and lifecycle state machine with persistence.
2. Introduce the platform messaging contract, envelope, and schema-versioning rules.
3. Introduce the Transactional Outbox and Outbox publisher, then the Transactional Inbox and idempotent consumers.
4. Deploy RabbitMQ as a separate durable service within the local Compose profile (see `add-local-compose-deployment`) and wire the broker abstraction to it.
5. Implement authorization, event mapping, and status validation over the messaging layer.
6. Implement approval and clarification exchange with persisted governance decisions.
7. Implement session recovery, idempotency, and reconciliation, including Outbox backlog and dead-letter visibility.
8. Homologate the pinned Hermes version, then integrate the first orchestrator adapter behind the platform-owned interface, translating between the messaging contract and the Hermes protocol.
9. No data migration is required because no executions exist yet.

## Architectural Review Reconciliation

The 2026-12-11 Final Architectural Review returned **BLOCK**. This design's Non-Goals said not to implement messaging integration, RabbitMQ configuration, Outbox/Inbox workers, or database tables, while the task list required them. That contradiction is resolved by segregating ownership: application-level messaging completion, real RabbitMQ infrastructure, and Hermes runtime homologation are now tracked by focused changes. The baseline implementation remains subject to those changes and is not approved for archive until the blocking findings are implemented and reviewed.

The review finding IDs and their focused changes are recorded in `proposal.md` and `tasks.md`.

## Archive Sequencing Procedure

Repository policy requires `openspec/specs/` to contain only behavior already merged into `main`. With the installed OpenSpec `2.3.0`, `openspec archive` both updates main specs and moves the change; it must therefore run on an updated `main`, not on an unmerged feature branch.

The required procedure is:

1. Implement and review the orchestration baseline and every required correction on their feature branches; keep all behavior in change deltas.
2. Squash-merge the implementation pull requests into `main`.
3. From updated `main`, archive `add-control-plane-orchestration` so its ADDED deltas create the baseline `execution-lifecycle` and `messaging-infrastructure` specifications.
4. Run `openspec validate --specs` and commit the archive move plus synchronized specs through the repository's post-merge workflow.
5. Archive the focused follow-up changes in dependency order, each after its implementation is merged and after its MODIFIED target specs exist. Run `openspec validate --specs` after every archive.
6. Never archive a focused change before the orchestration baseline archive when its delta uses MODIFIED or RENAMED operations against a capability that baseline introduces.

This ordering preserves every delta and avoids the strict-validation informational warning that MODIFIED deltas currently target not-yet-existing main specs.
