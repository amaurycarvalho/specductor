# local-messaging-environment Specification

## Purpose

Defines the reproducible local RabbitMQ environment, the platform-owned broker adapter, the durable messaging topology, and the real-broker integration evidence required to validate the Control Plane messaging architecture.

## Requirements

### Requirement: Default local RabbitMQ service

The default local Docker Compose environment SHALL provide a RabbitMQ service pinned to an official, verified RabbitMQ image version or immutable digest, with durable storage, a supported health check, and loopback-only host exposure.

#### Scenario: Starting the default environment

- **WHEN** an operator starts the default local environment
- **THEN** RabbitMQ starts as part of that environment and becomes healthy without starting Hermes

#### Scenario: Exposing broker interfaces

- **WHEN** the RabbitMQ service publishes host ports for local diagnostics or tests
- **THEN** the AMQP and management interfaces are bound to loopback rather than a public interface

#### Scenario: Restarting with persistent data

- **WHEN** the RabbitMQ container restarts with its configured volume
- **THEN** durable exchanges, queues, and persistent messages survive the restart

### Requirement: Pinned broker image and runtime version

The local RabbitMQ service SHALL use an official image pinned to a specific version or immutable digest, and the selected version and digest SHALL be documented with the environment.

#### Scenario: Reviewing broker provenance

- **WHEN** an operator or reviewer inspects the local messaging environment
- **THEN** the RabbitMQ version, image reference, and digest are recorded and no unversioned `latest` reference is required

### Requirement: Platform-owned topology declaration

The platform SHALL declare the messaging topology from the existing platform messaging contract as its single source, including durable topic exchanges, durable queues, bindings, retry handling, and dead-letter routing.

#### Scenario: Declaring the topology repeatedly

- **WHEN** the platform initializes the broker topology more than once
- **THEN** the declarations are idempotent and do not fail because objects already exist

#### Scenario: Inspecting the declared topology

- **WHEN** an integration test inspects the broker after initialization
- **THEN** the required exchanges, queues, bindings, and dead-letter configuration are present

### Requirement: Real broker adapter compatibility

The platform SHALL implement its broker abstraction with a real RabbitMQ adapter that supports publication, publisher confirmation, consumption, manual acknowledgement, negative acknowledgement, requeue, dead-letter behavior, metadata, and connection lifecycle.

#### Scenario: Publishing with confirmation

- **WHEN** the platform publishes a message through the real broker adapter
- **THEN** publication is reported successful only after the broker confirms it

#### Scenario: Connection loss

- **WHEN** the broker connection is lost
- **THEN** the adapter detects the loss and does not report unconfirmed publication as successful

#### Scenario: Reconnection

- **WHEN** the broker becomes available again
- **THEN** the adapter can reconnect and continue publishing or consuming without changing the platform messaging contract

### Requirement: Durable delivery with at-least-once semantics

The messaging environment SHALL use durable exchanges, durable queues, and persistent messages where reliability requires them, and SHALL NOT claim end-to-end exactly-once delivery.

#### Scenario: Broker restart with pending messages

- **WHEN** the broker restarts while persistent messages are pending in durable queues
- **THEN** the messages remain available for consumption after recovery

#### Scenario: Declared guarantee

- **WHEN** the platform describes delivery guarantees
- **THEN** it states at-least-once delivery with idempotent consumers rather than exactly-once execution

### Requirement: Bounded retry and dead-letter handling

The local messaging environment SHALL apply bounded retry behavior and route exhausted or poison messages to a dead-letter path visible to operators.

#### Scenario: Transient processing failure

- **WHEN** a consumer fails a message that is eligible for retry
- **THEN** the message is retried within the configured bound and delay policy

#### Scenario: Exhausted retries

- **WHEN** a message exceeds the configured retry bound
- **THEN** it is routed to the dead-letter path instead of retrying indefinitely

#### Scenario: Controlled dead-letter recovery

- **WHEN** an operator reprocesses a dead-lettered message
- **THEN** reprocessing still obeys authorization and idempotency controls

### Requirement: PostgreSQL and RabbitMQ integration validation

The integration suite SHALL validate the Transactional Outbox and Inbox against both PostgreSQL and a real RabbitMQ broker, including atomic commits, rollback, publisher confirmation, duplicate delivery, acknowledgement timing, and recovery.

#### Scenario: Atomic state and Outbox commit

- **WHEN** a business state change and its Outbox record are committed
- **THEN** both are durable or neither is committed

#### Scenario: Publication failure

- **WHEN** publication fails before broker confirmation
- **THEN** the Outbox record is not marked published and remains eligible for retry

#### Scenario: Duplicate delivery

- **WHEN** a message is delivered more than once
- **THEN** the Inbox prevents repeated business effects and the delivery is acknowledged idempotently

#### Scenario: Broker unavailable after commit

- **WHEN** the broker is unavailable after business state and an Outbox record commit
- **THEN** the unpublished record remains recoverable and is published after the broker returns

#### Scenario: Outbox backlog and retention

- **WHEN** published Outbox records are retained or cleaned up while other records are pending
- **THEN** backlog visibility and cleanup behavior are verified without losing pending obligations or suppressing duplicate publication evidence

### Requirement: Real-broker evidence is separate from unit tests

RabbitMQ integration tests SHALL run against a real broker and PostgreSQL, and in-memory broker doubles SHALL NOT be presented as evidence of RabbitMQ compatibility.

#### Scenario: Running integration tests

- **WHEN** the RabbitMQ integration test profile runs
- **THEN** the tests connect to the configured real broker and report connectivity, topology, Outbox, Inbox, retry, dead-letter, and recovery results separately

#### Scenario: Broker environment absent

- **WHEN** the real RabbitMQ environment is not available
- **THEN** standard tests may skip the RabbitMQ integration group, and the run does not report RabbitMQ integration as verified

### Requirement: Local broker security and configuration

The local messaging environment SHALL obtain credentials from external configuration, use least-privilege broker access, avoid committed default production credentials, and isolate broker interfaces and networks.

#### Scenario: Credential configuration

- **WHEN** the local environment starts
- **THEN** broker credentials are supplied from environment or secret configuration rather than committed in the repository

#### Scenario: Restricted exposure

- **WHEN** the broker's management or messaging interface is exposed for local development
- **THEN** it remains restricted to the local environment and is not published to a public interface

#### Scenario: Resource boundaries

- **WHEN** the broker is defined in the local Compose environment
- **THEN** explicit resource limits and network boundaries are declared
