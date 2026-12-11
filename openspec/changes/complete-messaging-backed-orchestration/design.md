# Design

## Context

The baseline has an Outbox publisher and an Inbox processor, but no command consumer invokes the orchestration adapter and no event consumer carries runtime events back through the Inbox. The prior design/task set claimed RabbitMQ infrastructure and application completion in one change, which obscured ownership.

## Decisions

### 1. Three separate responsibilities

- Application orchestration: command/event wiring, authorization revalidation, handler unit of work, execution state, audit.
- RabbitMQ infrastructure: real broker adapter, topology, confirms, acknowledgements, retry/DLQ, reconnection, broker-backed tests. Owned by `add-local-rabbitmq-messaging-infrastructure`.
- Local runtime homologation: Hermes Compose profile and actual runtime evidence. Owned by `add-hermes-runtime-homologation-environment`.

This change owns only the first responsibility and consumes the other changes' contracts.

### 2. Outbound command path

An execution operation commits business state and an Outbox record. The Outbox publisher publishes the command. A command consumer loads the envelope, revalidates authorization, invokes the adapter, and persists the returned runtime reference with the execution session. Dispatch failure is recorded and never converted to acceptance.

### 3. Inbound event path

The adapter publishes translated runtime events. An Inbox consumer checks message identity, loads the execution and attempt, validates the event, applies the transition and audit record, records the Inbox row, and commits. Only after commit does it acknowledge. Duplicate delivery bypasses the handler and is acknowledged idempotently.

### 4. Unit-of-work contract

Handlers do not commit independently. The consumer supplies a unit-of-work/session boundary to the handler and owns the commit. The existing service method that commits internally is refactored or wrapped so it can participate in the consumer transaction.

### 5. RabbitMQ evidence is external

This change does not claim RabbitMQ integration. Its end-to-end tests use the real broker once the RabbitMQ infrastructure change lands. Until then, unit and application-integration tests use the broker abstraction and do not claim real-broker evidence.

## Migration Plan

1. Define the command and event consumer boundaries and unit-of-work contract.
2. Implement command consumption and runtime-reference persistence.
3. Implement event consumption through the Inbox with one commit.
4. Refactor execution event handling to avoid independent commits in the consumer path.
5. Add end-to-end tests against the real RabbitMQ dependency when available.
