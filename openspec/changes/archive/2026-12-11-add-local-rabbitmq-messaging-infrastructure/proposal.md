# Proposal

## Why

The orchestration baseline has no real RabbitMQ adapter, topology declaration, or broker-backed tests; its reliability is proven only against an in-memory broker. This is **MEDIUM-07** and is a prerequisite for demonstrating the end-to-end messaging requirement. The prior combined environment change mixed RabbitMQ infrastructure with Hermes homologation, obscuring ownership.

## What Changes

- Add a pinned RabbitMQ service to the default local Compose environment.
- Implement the real RabbitMQ adapter and durable topology behind the existing broker abstraction.
- Validate publisher confirms, manual acknowledgements, retries, dead-letter routing, restart recovery, and real-broker integration.
- Document the RabbitMQ version/digest, topology, configuration, test commands, and evidence.
- Keep RabbitMQ details in infrastructure; no new domain or application contract.
- Preserve RabbitMQ as transport only: PostgreSQL remains the authoritative state store and RabbitMQ is never the authority for business state, authorization, approval, or execution outcomes.

## Capabilities

### New Capabilities

- `local-messaging-environment`: Defines the reproducible local RabbitMQ service, platform-owned broker adapter, durable topology, retry/dead-letter behavior, and real-broker integration evidence.

### Modified Capabilities

None. The messaging contract remains owned by `messaging-infrastructure`.

## Impact

Affected files: Compose, environment examples, Make targets, messaging infrastructure, tests, and documentation. Depends on `add-control-plane-orchestration` for the broker abstraction and messaging contract. Does not depend on Hermes. Provides the real broker prerequisite for `complete-messaging-backed-orchestration` and `add-hermes-runtime-homologation-environment`. Does not by itself resolve HIGH-01; it supplies transport evidence. Blocks archiving `add-control-plane-orchestration`: yes, because RabbitMQ-backed reliability is required by the messaging contract.
