# Proposal

## Why

The execution service publishes an Outbox command, but no command consumer invokes the orchestration adapter and no event consumer carries runtime events through the Inbox. The adapter and lifecycle service are disconnected, so the messaging-backed orchestration requirement is not satisfied end-to-end. Real RabbitMQ transport is also absent from the orchestration baseline. This is **HIGH-01**, with **MEDIUM-03**, **MEDIUM-05**, **MEDIUM-07**, and **LOW-04**.

## What Changes

- Wire the outbound path: Control Plane operation → PostgreSQL transaction → Outbox → publisher → RabbitMQ → command consumer → authorization revalidation → Hermes adapter.
- Wire the inbound path: Hermes runtime → adapter → validated runtime event → messaging transport → Inbox consumer → transactional execution update → audit.
- Persist the runtime reference returned by the adapter with the execution session.
- Define a single-transaction handler contract so Inbox processing and business state changes commit atomically before acknowledgement.
- Make duplicate delivery, unsupported messages, and failed processing safe and idempotent.
- Reclassify real RabbitMQ adapter/topology/recovery work into `add-local-rabbitmq-messaging-infrastructure`; this change owns application-level orchestration completion and consumes the broker abstraction.
- Resolve the design/task contradiction by explicitly reclassifying RabbitMQ infrastructure rather than claiming it here.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `execution-lifecycle`: Adds the command-consumer and event-consumer integration path, runtime-reference persistence, and end-to-end messaging-backed dispatch/event requirements.
- `messaging-infrastructure`: Adds a single-transaction consumer handler contract and explicit application/transport responsibility boundaries.

## Impact

Affected code: application orchestration wiring, Inbox processing contract, execution session persistence, adapters, tests. Depends on `add-control-plane-orchestration` baseline, `enforce-fail-closed-runtime-dispatch`, and `add-local-rabbitmq-messaging-infrastructure` for real-broker evidence. Does not claim RabbitMQ reliability until the RabbitMQ infrastructure change lands. Blocks archiving `add-control-plane-orchestration`: yes.
