# Messaging-Backed Orchestration

- Status: Active
- Scope: Application-level command and event wiring for governed executions
- Related: `openspec/changes/complete-messaging-backed-orchestration/`, `docs/misc/rabbitmq-validation.md`

## Purpose

This document records the responsibility split for messaging-backed execution
orchestration and the boundary between application code, broker transport, and
the runtime adapter. Normative behavior remains in the OpenSpec specifications.

## Responsibilities

| Layer | Owns | Does not own |
| --- | --- | --- |
| Application orchestration | Command/event wiring, authorization revalidation, handler transaction boundaries, execution state, runtime-reference persistence, audit | RabbitMQ connections, topology, publisher confirms, broker retry/dead-letter mechanics |
| Messaging infrastructure | Broker abstraction, RabbitMQ adapter, durable topology, confirms, acknowledgements, retry, dead-letter routing, reconnection | Execution lifecycle, authorization policy, approval decisions |
| Runtime adapter | Translation between the platform dispatch/event contract and the pinned runtime protocol | Broker access, authoritative execution state, governance decisions |
| PostgreSQL | Authoritative execution, session, Outbox, Inbox, and audit state | Broker delivery guarantees or runtime session ownership |

## Command path

1. The Control Plane commits execution state and an Outbox command in one PostgreSQL transaction.
2. The Outbox publisher publishes `execution.requested` through the broker abstraction.
3. The command consumer loads the execution, validates the dispatch envelope and binding, revalidates authorization, and invokes the orchestration adapter.
4. A verified runtime acceptance is persisted on the execution session as the runtime reference.
5. The Inbox record and business changes commit together; only then is the broker delivery acknowledged.

Duplicate commands are acknowledged without redispatch once the original command
has been committed in the Inbox. Adapter failure or authorization rejection
leaves the execution unaccepted and does not persist a runtime reference.

## Event path

1. The runtime adapter translates a runtime event into a platform event envelope.
2. The event consumer validates execution identity, attempt, correlation, and the persisted runtime reference.
3. The existing event-reporting path applies the transition, event record, session update, and audit without committing independently.
4. The Inbox processor records the message identity in the same PostgreSQL transaction and commits.
5. Only after commit is the delivery acknowledged.

Duplicate message identities are idempotent. Stale or delayed events are recorded
as diagnostics instead of applying an incorrect transition. Events for unknown
executions, mismatched attempts, or executions without a runtime reference are
rejected without a state change.

## RabbitMQ ownership

The real RabbitMQ adapter, topology, confirmations, retry/dead-letter behavior,
reconnection, and real-broker recovery evidence are owned by
`add-local-rabbitmq-messaging-infrastructure`. This change consumes the platform
`MessageBroker` abstraction and does not claim RabbitMQ reliability on its own.

The `add-control-plane-orchestration` review reconciliation records the earlier
design/task contradiction and reassigns broker infrastructure to the focused
RabbitMQ change.

## Verification

Application-path tests use the deterministic in-memory broker. Real-broker
end-to-end dispatch and event tests run when `TEST_RABBITMQ_URL` is configured:

```text
make rabbitmq-test
11 passed
```

Actual Hermes runtime dispatch remains fail-closed until the runtime homologation
change verifies each capability. The adapter replacement boundary is exercised
with a recording test adapter and does not claim production runtime acceptance.
