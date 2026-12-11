# Design

## Context

The Compose environment currently defines only PostgreSQL. The platform has an in-memory broker and PostgreSQL Outbox/Inbox stores but no real RabbitMQ adapter or broker-backed tests. Official RabbitMQ `4.4.1-management` is available at digest `sha256:73dca939cbad888a3111f3db20800f1d30d6c66cae55339423bbfa4e7a425fb7`.

## Decisions

### 1. External pinned broker

Add RabbitMQ as a default Compose service using the pinned digest, a named data volume, a health check, resource limits, an internal network, and loopback-only published AMQP/management ports. Credentials come from external environment configuration.

### 2. Single topology source

Extend the existing infrastructure topology metadata with bindings, retry queues, and dead-letter routing. Declare it idempotently from the real adapter. Do not create a definitions file with a competing topology.

### 3. Adapter behavior

Use a synchronous RabbitMQ client behind `MessageBroker`. Publish with confirms. Consume with manual acknowledgement. Use retry-queue routing and `x-death` for bounded retry; route exhausted messages to the dead-letter path. Detect connection loss and reconnect with bounds.

### 4. Broker-backed tests

Use PostgreSQL plus the real broker for Outbox/Inbox, retry/DLQ, restart, and recovery tests. Do not treat the in-memory broker as RabbitMQ evidence. Separate the RabbitMQ group from standard tests with an explicit marker and command.

### 5. Evidence

Record the broker version/digest, topology, retry/DLQ configuration, test results, recovery scenarios, and limitations in a dedicated RabbitMQ validation document. Report RabbitMQ results independently from Hermes.

## Migration Plan

1. Add the Compose service and configuration.
2. Add the client dependency and real adapter.
3. Declare topology and validate it against the broker.
4. Add broker-backed Outbox/Inbox, retry/DLQ, restart, recovery, and envelope tests.
5. Document evidence and commands.

### 6. Transport-only authority boundary

RabbitMQ remains infrastructure and transport. It is not authoritative for business state, execution lifecycle, authorization, approvals, or outcomes. PostgreSQL remains the authoritative state store, and the Control Plane reconstructs state from PostgreSQL rather than retained broker messages. The local validation environment does not create a second source of truth.
