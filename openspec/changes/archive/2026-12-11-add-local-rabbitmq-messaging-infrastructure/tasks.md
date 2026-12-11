# Tasks

## 1. Local RabbitMQ service

- [x] 1.1 Add the pinned RabbitMQ management service to default Compose with a named volume, health check, resource limits, internal network, and loopback-only AMQP/management ports; verify `docker compose config` and a healthy service.
- [x] 1.2 Add external credential/vhost placeholders and least-privilege broker user initialization; verify no secrets are committed and broker permissions are scoped.
- [x] 1.3 Add Make targets or scripts to start, inspect, and stop the messaging environment; verify PostgreSQL and RabbitMQ start without Hermes.

## 2. Real broker adapter and topology

- [x] 2.1 Add a RabbitMQ client dependency and update the lockfile; verify installation through `uv`.
- [x] 2.2 Extend the existing topology metadata into the single source for durable exchanges, queues, bindings, retry, and dead-letter routing; verify a unit test covers the complete topology.
- [x] 2.3 Implement the real RabbitMQ adapter with publisher confirms, manual ack, nack/requeue, retry routing, dead-letter routing, connection detection, and bounded reconnection; verify adapter unit tests.
- [x] 2.4 Implement idempotent topology declaration and repeated initialization; verify the required broker objects exist after repeated startup.

## 3. Broker-backed tests

- [x] 3.1 Add pytest markers/configuration for RabbitMQ integration and verify standard tests do not require the broker.
- [x] 3.2 Add connectivity, connection-loss, reconnection, topology, and repeated-initialization tests against the real broker.
- [x] 3.3 Add PostgreSQL plus real-RabbitMQ Outbox tests for atomic commit, rollback, publication, confirmation, failure, interrupted-publication recovery, concurrent publishers, duplicate publication, retention/cleanup, and backlog visibility.
- [x] 3.4 Add PostgreSQL plus real-RabbitMQ Inbox tests for new/duplicate delivery, ack-after-commit, failure-before-commit, and redelivery.
- [x] 3.5 Add retry and dead-letter tests for transient failure, bounded attempts, delay, exhaustion, poison messages, DLQ visibility, and controlled reprocessing.
- [x] 3.6 Add recovery tests for broker restart, publisher/consumer restart, lost acknowledgements, duplicate delivery, temporary unavailability, pending Outbox publication, and uncertain outcomes.
- [x] 3.7 Add envelope/correlation/schema tests and verify malformed or unsupported messages are rejected or dead-lettered safely.
- [x] 3.8 Document RabbitMQ version/digest, topology, retry/DLQ, test results, recovery scenarios, and limitations; verify real-broker evidence is distinct from in-memory tests.
- [x] 3.9 Add Make targets/scripts for the RabbitMQ test group and cleanup; verify missing broker environment fails clearly for an explicit run.

## 4. Validation

- [x] 4.1 Run the RabbitMQ integration group and verify all applicable scenarios report independently.
- [x] 4.2 Run strict OpenSpec validation for this change.
