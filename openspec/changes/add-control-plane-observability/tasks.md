# Tasks

## 1. Configuration and telemetry lifecycle

- [ ] 1.1 Define the telemetry configuration schema and defaults from `design.md` for enablement, OTLP endpoint and transport, headers or exporter credentials, service name and namespace, environment, export timeout, batch and queue limits, sampling ratio, and resource attributes; verify validation accepts a complete configuration and rejects an invalid protocol or a missing endpoint when enabled.
- [ ] 1.2 Implement external configuration and secret-reference loading for telemetry so exporter credentials are non-secret references; verify a literal credential value is rejected or redacted and startup logs contain no secret value.
- [ ] 1.3 Implement the telemetry disabled and enabled lifecycle; verify disabled mode initializes no exporters and business operations run unchanged, and enabled mode with a missing or invalid endpoint stays disabled with a diagnostic while startup completes.
- [ ] 1.4 Implement bounded telemetry shutdown; verify shutdown completes within its configured bound and an unreachable destination does not block process termination.
- [ ] 1.5 Test the configuration matrix: disabled, enabled with only an endpoint, OTLP/gRPC, OTLP/HTTP, invalid protocol, missing endpoint, and literal credential; verify the tests are deterministic and require no live backend.
- [ ] 1.6 Document the telemetry configuration contract and the external Grafana Stack integration expectations; verify the documented example configuration validates against the schema.

## 2. OpenTelemetry provider and export foundation

- [ ] 2.1 Create the shared telemetry provider setup for traces, metrics, and logs with resource attributes for service name, namespace, version, and environment; verify in-process exporters observe those resource attributes.
- [ ] 2.2 Implement OTLP export selection for OTLP/gRPC and OTLP/HTTP where supported; verify a mock OTLP receiver receives telemetry for each transport and the configured timeout is honored.
- [ ] 2.3 Configure bounded batch processors and periodic readers for all signals with queue size, schedule delay, maximum export batch size, and export timeout; verify a saturated queue drops records without unbounded memory growth or blocking a business thread.
- [ ] 2.4 Implement export failure isolation; verify an unreachable destination produces exporter diagnostics while a business transaction, authorized operation, lifecycle transition, and message processing still succeed.
- [ ] 2.5 Implement configurable parent-based trace sampling with the default ratio from `design.md`; verify sampled and unsampled behavior with an in-process exporter and that sampling has no effect when telemetry is disabled.
- [ ] 2.6 Test exporter initialization, export, and shutdown with an in-process in-memory exporter and a controlled mock OTLP server; verify no test depends on a live Grafana installation.

## 3. Context propagation and correlation

- [ ] 3.1 Configure W3C Trace Context propagation for inbound and outbound HTTP; verify context is injected and extracted, and an invalid incoming context starts a new root trace.
- [ ] 3.2 Propagate trace context and preserve `correlation_id` and `causation_id` through asynchronous messaging metadata under the messaging schema-versioning rules; verify an end-to-end test links producer and consumer spans and preserves both identifiers.
- [ ] 3.3 Verify trace continuity is not claimed across external systems without propagation; verify an external call that does not accept context produces related but separate traces while retaining correlation identifiers.

## 4. API and application instrumentation

- [ ] 4.1 Instrument HTTP server spans and request count, latency, and status-category metrics; verify a request produces a span and bounded metric attributes with no high-cardinality identifiers.
- [ ] 4.2 Instrument application operation spans and duration and outcome metrics; verify an unauthorized or failed operation records a bounded failure category without sensitive identity data.
- [ ] 4.3 Instrument authentication and authorization outcomes using bounded categories; verify no credentials or sensitive identity data appear in emitted telemetry.

## 5. Persistence and transaction instrumentation

- [ ] 5.1 Instrument database operation spans and latency and failure metrics; verify a query produces a span and bounded attributes with no high-cardinality identifiers.
- [ ] 5.2 Instrument transaction boundary spans and commit and rollback outcome metrics; verify commit and rollback are distinguishable and correlated with the enclosing operation.

## 6. Messaging, Outbox, and Inbox instrumentation

- [ ] 6.1 Instrument Outbox persistence and publication spans and backlog and publication-failure metrics; verify backlog and failure visibility and that `execution_id` and `project_id` are not metric dimensions.
- [ ] 6.2 Instrument Inbox consumption spans and processing-outcome metrics; verify consumption, duplicate delivery, and idempotent handling are observable.
- [ ] 6.3 Instrument RabbitMQ publication and consumption failures, retry counts, dead-letter events, and background worker health and latency metrics; verify only bounded attributes are emitted.
- [ ] 6.4 Verify trace context and correlation propagate through the Outbox to RabbitMQ to Inbox path; verify a linked trace spans publication and consumption where propagation is implemented.

## 7. Orchestration instrumentation

- [ ] 7.1 Instrument execution request, dispatch, state-count, duration, queue and dispatch latency, stale detection, reconciliation, retry and recovery, and handoff outcome metrics; verify only bounded attributes are emitted.
- [ ] 7.2 Instrument orchestration adapter dispatch and response spans and Hermes response latency and failure-category metrics; verify the Control Plane reports only observed handoff behavior and does not claim runtime-internal visibility.
- [ ] 7.3 Verify the messaging observability work transferred from `add-control-plane-orchestration` task `6.9` satisfies orchestration's existing requirement through the shared conventions: broker availability, queue depth, publication and consumer failures, retry counts, dead-letter volume, Outbox backlog, Inbox status, processing latency, stale executions, reconciliation activity, and correlation identifiers without secrets; verify an execution can be traced end to end without duplicating orchestration-owned measurements.

## 8. Structured logs, redaction, and audit separation

- [ ] 8.1 Implement structured log records with timestamp, severity, service name, environment, trace and span identifiers, correlation and causation identifiers, execution identifier when applicable, and operation or component; verify required fields are present and trace and span correlation works.
- [ ] 8.2 Implement redaction and sanitization for credentials, tokens, passwords, private keys, unrestricted payloads, and untrusted external input; verify secret-bearing and untrusted-input fixtures never emit their values.
- [ ] 8.3 Verify audit records are written independently of telemetry and remain available when telemetry is disabled or failing; verify operational logs never substitute for audit records.

## 9. Cardinality, privacy, and resource attributes

- [ ] 9.1 Enforce a metric attribute allowlist or denylist so `project_id`, `repository_id`, `execution_id`, `actor_id`, `correlation_id`, `causation_id`, and arbitrary user values cannot become metric dimensions; verify a forbidden attribute is rejected or dropped.
- [ ] 9.2 Restrict resource attributes to service identity, version, and environment; verify hostnames, usernames, paths, IP addresses, and project or user identifiers are not exported.
- [ ] 9.3 Verify investigation identifiers remain available in spans and logs under applicable access controls while remaining absent from metric dimensions.
- [ ] 9.4 Add a static or import-boundary check proving no domain module imports OpenTelemetry, exporter libraries, or vendor or broker telemetry APIs; verify the check fails on a deliberate violation.

## 10. Health, diagnostics, and external boundary

- [ ] 10.1 Separate application health from exporter health; verify an export outage leaves application health healthy while the exporter condition is reported separately.
- [ ] 10.2 Implement authorized internal diagnostics for exporter initialization, export failures, dropped telemetry, queue saturation, last successful export, and pipeline shutdown without secrets; verify diagnostics are absent from public health endpoints.
- [ ] 10.3 Verify diagnostic collection does not recursively generate excessive telemetry, for example by not self-instrumenting the diagnostic path.
- [ ] 10.4 Verify no Grafana, Prometheus, Loki, Tempo, Mimir, Alloy, or Collector service is required or added to the Compose deployment; verify export to a remote mock OTLP collector works without co-location.
- [ ] 10.5 Verify telemetry is not used as an authorization, business-state, or audit source of truth, and that no capability depends on a telemetry vendor or broker-specific telemetry API.

## 11. Validation

- [ ] 11.1 Run the full telemetry test suite with in-process exporters and a mock OTLP receiver; verify it passes deterministically without a live external observability platform.
- [ ] 11.2 Run `openspec validate add-control-plane-observability --strict` and `openspec validate --specs --strict`; verify both pass.
- [ ] 11.3 Run `git diff --check` and a dependency cycle check; verify only intended OpenSpec planning files changed, no archived change changed, all new tasks remain unchecked before implementation, and the dependency graph remains acyclic.
