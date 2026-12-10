# Proposal

## Why

The Control Plane now spans HTTP APIs, PostgreSQL transactions, Outbox and Inbox processing, RabbitMQ messaging, orchestration dispatch, webhook ingestion, and provisioning boundaries, but no capability owns a shared telemetry contract. Each capability is free to invent its own logging, metrics, and tracing conventions, while an external observability platform has no standardized way to collect, correlate, visualize, or alert on Control Plane behavior. Without a common OpenTelemetry-based contract, operators cannot trace an execution across asynchronous boundaries, cannot distinguish application failures from telemetry-export failures, and risk vendor coupling or uncontrolled telemetry volume.

## What Changes

- Introduce the `control-plane-observability` capability as the single owner of shared Control Plane telemetry conventions, the instrumentation contract, OTLP export configuration, and telemetry operational behavior.
- Adopt OpenTelemetry as the instrumentation and export standard for metrics, distributed traces, structured logs, resource attributes, and W3C Trace Context propagation, without coupling the domain layer to OpenTelemetry SDK implementations.
- Define the initial MVP instrumentation scope at application, interface, and infrastructure boundaries, while leaving domain-specific measurements and events owned by each capability.
- Define an external, optional Grafana Stack integration path through configurable OTLP/gRPC and OTLP/HTTP endpoints; the Control Plane SHALL NOT embed Grafana or require Prometheus, Loki, Tempo, Alloy, or a Collector to operate.
- Define a configuration contract for enablement, endpoint, transport, credentials, service identity, environment, timeouts, batching, queue limits, sampling, and resource attributes, consistent with existing secrets-management and configuration-profile policies.
- Define bounded, failure-isolated export behavior so telemetry unavailability cannot roll back a transaction, block an authorized operation, change lifecycle state, fail message processing, or block startup indefinitely.
- Define metric cardinality and privacy rules that keep high-cardinality identifiers out of metric dimensions and keep credentials and sensitive payloads out of all telemetry.
- Define trace and log correlation that preserves existing `correlation_id` and `causation_id` semantics across asynchronous messaging boundaries.
- Define the distinction between application health and telemetry-exporter health, with non-sensitive internal diagnostics and no recursive self-instrumentation.
- Define an MVP sampling policy and explain behavior when sampling is enabled or telemetry is disabled.
- Complement, not duplicate, the observability requirements already owned by orchestration, provisioning, and deployment; audit-trail remains the authoritative governance record and SHALL NOT depend on this pipeline.
- Position this change immediately after `add-control-plane-orchestration` in the implementation sequence, depending on orchestration contracts and platform foundations but not on provisioning, GitHub integration, local deployment, or CI/CD.

## Capabilities

### New Capabilities

- `control-plane-observability`: Defines the shared Control Plane OpenTelemetry instrumentation contract, metrics, traces, and structured logs, OTLP export configuration, context propagation, cardinality and privacy constraints, failure isolation and resource bounds, health and diagnostics, sampling, and the optional external Grafana Stack integration boundary.

### Modified Capabilities

None. Existing observability requirements remain with their current owners: orchestration owns messaging and domain observability requirements, provisioning owns credential redaction, deployment owns platform health signals, and audit-trail owns the authoritative audit record. This change defines the shared telemetry conventions those capabilities reference rather than restating their domain-specific requirements.

## Impact

This change adds a capability specification, design, and implementation tasks for Control Plane observability. It depends on `add-control-plane-orchestration` for the execution lifecycle, messaging contract, correlation and causation identifiers, and Outbox/Inbox boundaries; on `add-configuration-profile-registry` for configuration and secret-reference policy; on `add-actor-identity-contract` for actor context semantics; on `platform-security-governance` and `docs/misc/threat-model.md` for credential and isolation constraints; and on `docs/adrs/0002-implementation-stack.md` for the Python implementation stack. It does not depend on `add-restricted-execution-provisioning`, `add-github-governance-integration`, `add-local-compose-deployment`, or `add-ci-release-distribution`, and it introduces no telemetry-vendor dependency into any domain capability. The external Grafana Stack, including OTLP Collector or Alloy, Prometheus or Mimir, Tempo, Loki, and Grafana, is an optional external consumer and is not part of the SpecDuctor deployment bundle.
