# Spec Delta

## ADDED Requirements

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
