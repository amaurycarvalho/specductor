# hermes-homologation Specification

## Purpose

Defines the optional local Hermes Agent environment, the real runtime adapter, the homologation test groups, and the evidence required to distinguish implemented Control Plane contracts, tested adapter behavior, and verified Hermes runtime behavior.

## Requirements

### Requirement: Optional Hermes environment profile

Hermes SHALL be provided as an optional local Compose profile, and the default local environment SHALL continue to operate without Hermes.

#### Scenario: Starting without Hermes

- **WHEN** an operator starts the default local environment without selecting the Hermes profile
- **THEN** PostgreSQL and RabbitMQ start and all standard non-Hermes tests can run without Hermes

#### Scenario: Starting with Hermes

- **WHEN** an operator starts the Hermes homologation profile
- **THEN** the same default infrastructure plus a pinned Hermes runtime become available for homologation tests

### Requirement: Pinned Hermes runtime provenance

The Hermes service SHALL use an actual published Hermes Agent version pinned to a verified image digest, and the version, digest, source, and runtime limitations SHALL be documented.

#### Scenario: Reviewing Hermes provenance

- **WHEN** a reviewer inspects the homologation environment
- **THEN** the Hermes version, image reference, digest, and upstream source are recorded without an unverified `latest` reference

#### Scenario: Runtime assumptions

- **WHEN** a Hermes capability is configured or tested
- **THEN** it is based on the pinned version and official runtime documentation rather than an invented or assumed capability

### Requirement: Hermes runtime isolation

The Hermes service SHALL run with least privilege, SHALL NOT receive Docker socket access, unrestricted host filesystem access, or direct PostgreSQL or RabbitMQ access, and SHALL be isolated from project execution environments.

#### Scenario: Container security review

- **WHEN** the Hermes container is inspected
- **THEN** it has no Docker socket mount and no unrestricted host filesystem mount

#### Scenario: Network isolation

- **WHEN** Hermes runs in the homologation profile
- **THEN** it can reach only its explicitly required API surface and cannot reach the platform PostgreSQL or RabbitMQ services

#### Scenario: Runtime user

- **WHEN** Hermes runs in the container
- **THEN** its application processes run as the runtime's non-root user as supported by the pinned image

### Requirement: Real Hermes adapter boundary

The Control Plane SHALL implement a real Hermes adapter behind the existing platform-owned orchestration interface, translating the platform dispatch contract into the pinned Hermes API and translating Hermes runtime events back into platform events.

#### Scenario: Dispatching an authorized execution

- **WHEN** an authorized execution command reaches the Hermes adapter
- **THEN** the adapter submits the run to the pinned Hermes API and returns the runtime run reference only after the runtime accepts the request

#### Scenario: Runtime rejection

- **WHEN** Hermes rejects or cannot accept a dispatch
- **THEN** the adapter reports failure explicitly and does not report a false acceptance or completion

#### Scenario: Adapter replacement

- **WHEN** a different runtime implements the platform orchestration interface
- **THEN** the Control Plane preserves its persisted execution records and lifecycle independently of the Hermes adapter

### Requirement: Homologation validates the existing messaging boundary

Homologation SHALL validate the Hermes adapter through the existing platform messaging-backed dispatch and event contract without redefining that contract or giving Hermes a direct broker dependency.

#### Scenario: Command path validation

- **WHEN** the Control Plane publishes an execution command
- **THEN** homologation verifies that the command reaches the adapter through the existing messaging contract and is translated into the pinned Hermes request

#### Scenario: Event path validation

- **WHEN** Hermes reports progress, completion, failure, or interruption
- **THEN** homologation verifies that the adapter event returns through the existing messaging and Inbox path before authoritative state changes

#### Scenario: Runtime reference persistence validation

- **WHEN** a Hermes run is accepted
- **THEN** homologation verifies that the existing execution command path persists the runtime reference needed for later status, cancellation, and recovery

### Requirement: Control Plane authority over execution

Hermes SHALL remain an external execution runtime and SHALL NOT own persistent execution state, authorization, approval decisions, timeout policy, or final lifecycle outcomes.

#### Scenario: Runtime reports a result

- **WHEN** Hermes reports a result
- **THEN** the Control Plane validates the report against persisted execution identity and policy before changing lifecycle state

#### Scenario: Runtime claims completion

- **WHEN** Hermes reports completion or other terminal behavior
- **THEN** the Control Plane remains the authority that records the final governed outcome

### Requirement: Session, cancellation, and timeout validation

Homologation SHALL exercise actual Hermes session behavior, cancellation, and cancellation outcome handling, and SHALL verify that timeout enforcement remains under Control Plane authority.

#### Scenario: Session correlation

- **WHEN** a Hermes run is started for an execution attempt
- **THEN** the run and session reference are correlated with the execution and attempt identifiers

#### Scenario: Cancellation propagation

- **WHEN** an authorized cancellation is requested
- **THEN** the adapter requests runtime cancellation and the observed Hermes behavior and eventual outcome are recorded

#### Scenario: Non-cooperative runtime

- **WHEN** the runtime does not terminate promptly after cancellation or exceeds its authorized time
- **THEN** the Control Plane still records its own terminal or recoverable outcome rather than waiting indefinitely

### Requirement: Approval capability homologation

Homologation SHALL investigate actual Hermes approval support, SHALL test a complete approval exchange only when the pinned runtime supports it, and SHALL keep approval decisions under Control Plane authority.

#### Scenario: Supported approval exchange

- **WHEN** the pinned Hermes runtime exposes a verified approval request and response flow
- **THEN** the complete exchange is tested and the Control Plane records the only authoritative decision

#### Scenario: Unsupported or unverified approval behavior

- **WHEN** Hermes approval behavior is not verified for the pinned runtime
- **THEN** the capability is recorded as unverified or unsupported and is not reported as homologated

#### Scenario: Uncorrelated approval response

- **WHEN** an approval response cannot be correlated to the authorized execution or operation
- **THEN** the Control Plane rejects it and does not treat it as approval

### Requirement: Hermes restart and recovery validation

Homologation SHALL exercise Hermes restart and communication interruption, and the Control Plane SHALL reconcile uncertain execution outcomes from persisted state.

#### Scenario: Hermes restart during execution

- **WHEN** Hermes restarts while an execution is active
- **THEN** the Control Plane observes the interruption or uncertain outcome and reconciles it from persisted state

#### Scenario: Duplicate or delayed runtime notification

- **WHEN** a runtime notification is duplicated or delivered late
- **THEN** the Control Plane handles it idempotently and does not apply an incorrect transition

### Requirement: Homologation evidence classification

Homologation evidence SHALL record each capability with expected behavior, observed behavior, test reference, pinned Hermes version and digest, environment assumptions, result, limitations, and follow-up actions.

#### Scenario: Recording a capability

- **WHEN** a Hermes capability is exercised
- **THEN** its result is recorded as `verified`, `partially_verified`, `unsupported`, or `unverified` with reproducible evidence

#### Scenario: Separating the three dimensions

- **WHEN** homologation evidence is reviewed
- **THEN** Control Plane contract implementation, adapter behavior, and actual runtime behavior are reported separately

#### Scenario: Claiming verification

- **WHEN** a capability has not been exercised against the actual pinned runtime
- **THEN** it is not marked `verified`

### Requirement: Actual-runtime integration tests

Hermes integration tests SHALL use an actual running Hermes runtime and SHALL NOT present in-memory or simulated responses as homologation evidence.

#### Scenario: Running the Hermes homologation group

- **WHEN** the Hermes integration test profile runs against the configured runtime
- **THEN** the tests report runtime communication, dispatch, session, events, cancellation, approvals where supported, recovery, and security/isolation results independently from RabbitMQ results

#### Scenario: Hermes absent

- **WHEN** the Hermes runtime is not available
- **THEN** the run does not report Hermes homologation as successful and the standard suite does not fail solely because Hermes is absent

### Requirement: Separation of RabbitMQ and Hermes validation

RabbitMQ integration results and Hermes homologation results SHALL be reported independently, and success in one SHALL NOT be presented as evidence for the other.

#### Scenario: Independent reports

- **WHEN** RabbitMQ tests pass but Hermes tests do not run
- **THEN** the evidence reports RabbitMQ validation as verified and Hermes homologation as unverified

#### Scenario: Documentation

- **WHEN** the environment documentation is reviewed
- **THEN** RabbitMQ validation and Hermes homologation have distinct sections, commands, and evidence

### Requirement: Sensitive information and untrusted runtime data

Homologation SHALL verify that credentials are not exposed in logs or persisted payloads, and SHALL treat runtime events and repository content as untrusted data rather than platform policy.

#### Scenario: Credential exposure

- **WHEN** the adapter or test harness logs or persists a dispatch, event, or failure
- **THEN** Hermes credentials and other secrets are excluded or redacted

#### Scenario: Untrusted runtime content

- **WHEN** Hermes reports text or content derived from repository or agent input
- **THEN** the Control Plane does not treat that content as authorization, approval, or a platform policy decision

### Requirement: Readiness distinct from container availability

The homologation environment SHALL distinguish container availability from Hermes application readiness and SHALL verify readiness using the runtime's supported health or readiness surface.

#### Scenario: Container running but application not ready

- **WHEN** the Hermes container is running but its API or required configuration is not ready
- **THEN** the environment reports the runtime as not ready for homologation

#### Scenario: Readiness verification

- **WHEN** the Hermes runtime is considered ready
- **THEN** its supported health or readiness endpoint or procedure has been checked successfully
