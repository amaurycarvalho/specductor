# Design

## Context

See `proposal.md` - Why for the operational problem. The Control Plane is a Python service (ADR-0002) that already spans FastAPI, SQLAlchemy/PostgreSQL, an Outbox/Inbox, RabbitMQ, an orchestration adapter, and future webhook and provisioning consumers. Orchestration already defines domain observability for messaging in `add-control-plane-orchestration`, deployment already defines platform health signals in `deployment-and-operations`, and `audit-trail` remains the authoritative governance record.

This change is the shared owner of telemetry conventions, instrumentation boundaries, OTLP export configuration, and telemetry operational behavior. It consumes the correlation and causation semantics and the Outbox/Inbox boundaries from `add-control-plane-orchestration`, configuration and secret-reference policy from `add-configuration-profile-registry`, actor semantics from `actor-identity`, and credential and isolation constraints from `platform-security-governance` and `docs/misc/threat-model.md`. It does not own domain-specific measurements, which stay with each capability, and it does not depend on provisioning, GitHub integration, local deployment, or CI/CD.

The external observability platform is a Grafana Stack or any OTLP-compatible alternative. It is deployed outside SpecDuctor, may be remote, and is never required for the Control Plane to run.

## Goals / Non-Goals

**Goals:**

- Provide one instrumentation and export contract that all Control Plane capabilities can apply consistently.
- Export OpenTelemetry metrics, traces, and logs through configurable OTLP endpoints without vendor coupling.
- Keep telemetry optional, bounded, and failure-isolated from business behavior.
- Preserve `correlation_id` and `causation_id` across asynchronous boundaries and align them with W3C Trace Context.
- Enforce cardinality, privacy, and credential-isolation rules by construction.
- Distinguish application health from exporter health and expose non-sensitive diagnostics.

**Non-Goals:**

- Implement instrumentation, install OpenTelemetry packages, or modify runtime code; this change specifies only.
- Add Grafana, Prometheus, Mimir, Tempo, Loki, Alloy, or a Collector to the SpecDuctor Docker Compose deployment.
- Ship dashboards, alert rules, or Grafana provisioning assets.
- Change RabbitMQ deployment, messaging topology, or the platform message envelope contract.
- Introduce tail-based or adaptive sampling, a telemetry database, or a second observability control plane.
- Replace the audit trail or make audit depend on telemetry export.

## Decisions

### 1. OpenTelemetry is the single instrumentation standard

Metrics, traces, and logs use OpenTelemetry APIs, SDKs, and semantic conventions. A vendor-neutral standard was chosen over per-backend clients because it keeps Grafana, Prometheus, Loki, and Tempo interchangeable and avoids multiple instrumentation models. Application-specific wrappers are added only where a genuine cross-cutting need exists; they do not replace standard instrumentation.

Alternatives rejected: direct Prometheus client libraries, vendor agents, and a bespoke metric/log format each require separate exporters and couple the application to one backend family.

### 2. Instrumentation lives at boundaries, not in the domain

The domain layer stays free of OpenTelemetry and vendor imports. Instrumentation is introduced at:

| Boundary | Instrumentation |
| --- | --- |
| API/interface | HTTP server spans, request count/latency/status metrics, request-scoped log context |
| Application services | Use-case spans, operation duration counters, outcome and failure categories |
| Persistence | Database spans, query latency/failure metrics, explicit transaction boundary spans and commit/rollback outcomes |
| Messaging/Outbox/Inbox | Publication and consumption spans, backlog and processing metrics, retry and dead-letter counters |
| Orchestration adapter | Dispatch, response, handoff, and failure-category spans and metrics |
| External interfaces | Webhook ingestion and provisioning-request spans where those capabilities exist |

Where a capability needs to signal a domain outcome, it does so through its existing return values, events, or audit records; the boundary translates that into telemetry. This preserves the domain independence required by the proposal and lets the instrumentation be replaced without touching business rules.

### 3. Shared conventions, capability-owned measurements

The shared contract defines naming, attribute types, resource attributes, outcome categories, redaction, propagation, and export behavior. Each capability defines its own domain-specific measurements and events. The orchestration capability keeps ownership of its messaging and execution observability requirement; this capability supplies the conventions and pipeline it uses. No domain requirement is restated here, and `audit-trail` is never routed through the telemetry pipeline.

### 4. OTLP is the only export protocol

Telemetry leaves the Control Plane through OTLP/gRPC or OTLP/HTTP where the selected instrumentation supports each transport. A single protocol for all three signals keeps the configuration surface small and lets an external Collector, Alloy, or OTLP-compatible backend receive everything. No proprietary Grafana protocol or API is used.

### 5. Telemetry is disabled by default and opt-in

`telemetry.enabled` defaults to `false`. When disabled, no SDK providers or exporters are initialized beyond inert no-op behavior, so the Control Plane runs exactly as it does without an observability platform. When enabled, an OTLP endpoint is required. This default avoids accidental export, cost, and credential exposure and satisfies the operational-independence requirement.

Invalid telemetry configuration is surfaced in diagnostics and logs but does not block business startup; telemetry stays disabled until configuration is corrected. This was chosen over fail-closed startup because telemetry is non-critical and must never prevent an authorized operation. An operator can detect the misconfiguration through the documented diagnostics.

### 6. Export is bounded and failure-isolated

The implementation uses the supported OpenTelemetry SDK batch span processor, batch log record processor, and periodic metric reader with bounded queues, scheduled exports, export timeouts, and maximum export batch sizes. No custom unbounded queue and no unbounded retry loop is introduced. When a bounded queue is full, the SDK drops records according to its configured policy rather than blocking application threads.

Exporter initialization, export, and shutdown errors are caught at the telemetry boundary, recorded as non-telemetry diagnostics, and never propagated as business failures. Export failure cannot roll back a transaction, change lifecycle state, or fail message processing. Startup does not wait indefinitely for a telemetry backend because exporter initialization is local and bounded; connection failures surface asynchronously as export errors.

### 7. Sampling is simple and configurable

The default trace sampler is a parent-based trace ID ratio sampler with a conservative ratio (initially 0.1) configurable per deployment. A parent-based sampler preserves upstream decisions and avoids inconsistent sampling across services. Metrics are not sampled; logs follow their configured export and filtering policy rather than the trace sampler.

The default is deliberately simple because no requirement justifies tail-based or adaptive sampling. Error and failure investigation is preserved where the SDK supports sampler overrides or attributes; the design does not claim retention guarantees that the selected sampler cannot provide. When telemetry is disabled, sampling settings have no effect and nothing is exported.

### 8. W3C Trace Context plus platform correlation identifiers

Context propagation uses the W3C Trace Context propagator (`traceparent`, `tracestate`) for inbound HTTP, outbound HTTP, and asynchronous messages. The existing platform `correlation_id` and `causation_id` remain the authoritative business correlation identifiers in the message envelope and logs. Trace context is transport-level metadata and does not replace them; a missing or invalid incoming trace context causes a new root trace rather than trusting an untrusted external value.

Asynchronous propagation injects and extracts context through message metadata under the messaging contract's compatibility rules. If an additive envelope field is needed, it follows the messaging schema-versioning rules. Trace continuity is claimed only where context is actually propagated; calls to external systems that do not accept context produce linked but separate traces.

### 9. Metrics follow cardinality and naming rules

Metric names are namespaced (`specductor.*`) and reuse standard semantic conventions (`http.*`, `db.*`, `messaging.*`) where they apply. Metric attributes are bounded: operation, status category, component, message type, failure category, protocol, and similar enumerations. The following are forbidden as metric dimensions: `project_id`, `repository_id`, `execution_id`, `actor_id`, `correlation_id`, `causation_id`, and arbitrary user-provided values.

Detailed identifiers needed for investigation are recorded on spans and structured logs, subject to retention and access controls. This keeps series counts predictable and prevents a single busy project or user from exhausting metric storage.

### 10. Structured logs are shared but audit is separate

Logs are structured records with timestamp, severity, service name, environment, trace/span identifiers when available, correlation/causation identifiers, execution identifier when applicable, and operation or component. A redaction layer removes credentials, tokens, passwords, private keys, unrestricted message payloads, and sanitized untrusted external input before the record leaves the process. Trace and span identifiers are injected into log records so logs and traces correlate.

Operational logs never become the audit source of truth. Required audit records are written through `audit-trail` independently, with their own retention, and continue to work when the telemetry pipeline is unavailable.

### 11. Resource attributes identify the service without exposing infrastructure

Resource attributes include `service.name` (for example `specductor-control-plane`), `service.namespace`, `service.version`, and `deployment.environment`, plus an optional instance identifier for correlation. Hostnames, usernames, filesystem paths, IP addresses, and project/user identifiers are not exposed as resource attributes. Resource attributes are configurable only within the documented allowlist.

### 12. Health and telemetry diagnostics are distinct surfaces

The public application health signal reflects business dependencies and process liveness, never exporter connectivity. Exporter state is reported through a separate authorized internal diagnostic surface and through the telemetry pipeline's own counters where safe. Diagnostics cover exporter initialization, export failures, dropped records, queue saturation, last successful export, and pipeline shutdown without exposing secrets. Diagnostic paths avoid emitting telemetry recursively (for example, by not instrumenting the diagnostic scraper itself) so a failing exporter cannot amplify its own load.

### 13. The Grafana Stack is external and optional

The Control Plane exports to OTLP endpoints only. It does not embed Grafana, require Prometheus/Loki/Tempo/Mimir/Alloy, depend on Grafana APIs, or assume co-location. A remote collector is a first-class configuration. No collector is added to the SpecDuctor Compose deployment by this change. A local optional collector profile is a possible future, separately scoped deployment capability and is not introduced here without a concrete requirement.

### 14. Configuration follows existing secret and profile policy

Telemetry configuration is loaded from external configuration following `configuration-profile-registry` and `platform-security-governance`. Exporter credentials are non-secret references resolved from the external secret source, delivered as OTLP headers or supported exporter credentials, redacted from logs and diagnostics, and never stored in source control, resource attributes, metrics, or traces. A shared telemetry pipeline must not expose one project's credentials or restricted data to another project.

## Configuration contract

The following keys are the initial contract. Exact file or environment binding follows the existing configuration loader; names are illustrative until implemented and are versioned as configuration.

| Setting | Purpose | Default |
| --- | --- | --- |
| `telemetry.enabled` | Enable telemetry initialization and export | `false` |
| `telemetry.otlp.endpoint` | OTLP endpoint URL for the external collector/backend | none; required when enabled |
| `telemetry.otlp.protocol` | Transport: `grpc` or `http/protobuf` | `grpc` |
| `telemetry.otlp.headers` | Secret-referenced authentication headers/credentials | none |
| `telemetry.otlp.insecure` | Allow non-TLS OTLP where policy permits | `false` |
| `telemetry.service.name` | Resource `service.name` | `specductor-control-plane` |
| `telemetry.service.namespace` | Resource `service.namespace` | `specductor` |
| `telemetry.environment` | Resource `deployment.environment` | deployment-defined |
| `telemetry.export.timeout_ms` | Per-export timeout | bounded default |
| `telemetry.batch.max_queue_size` | Bounded queue per signal | bounded default |
| `telemetry.batch.schedule_delay_ms` | Batch flush interval | bounded default |
| `telemetry.batch.max_export_batch_size` | Maximum records per export | bounded default |
| `telemetry.sampling.trace_ratio` | Parent-based trace sampling ratio | `0.1` |
| `telemetry.resource.attributes` | Allowlisted additional resource attributes | none |

The expected integration contract for an external Grafana Stack is therefore: receive OTLP over gRPC or HTTP, map resource attributes to service identity, correlate traces and logs through trace/span identifiers and `correlation_id`/`causation_id`, and treat exported data as observational only. No SpecDuctor-specific Grafana plugin, API, or data model is required.

## Cardinality and privacy summary

- Metric dimensions are bounded enumerations; identifiers stay in spans and logs.
- Resource attributes identify service, version, and environment only.
- Logs and telemetry redact secrets and sanitize untrusted input.
- Exporter credentials are external secret references and never appear in exported data.
- Telemetry is observational only; it is not an authorization, lifecycle, or audit source of truth.
- No domain module imports a telemetry vendor or broker-specific telemetry API.

## Failure isolation and resource limits

| Failure | Expected behavior |
| --- | --- |
| Telemetry disabled or unconfigured | No export; business operations unaffected |
| Invalid telemetry configuration | Telemetry stays disabled; diagnostic and log entry recorded; startup continues |
| Destination unreachable | Export attempts fail and time out; business operations continue; diagnostics report the failure |
| Bounded queue saturated | Excess telemetry is dropped per SDK policy; no unbounded memory growth or blocking |
| Exporter shutdown slow | Shutdown is bounded and does not prevent process termination |
| Application dependency failure | Application health reflects it independently of exporter health |

## Testing and validation strategy

Tests are deterministic and do not require a live Grafana Stack:

- In-process in-memory exporters/readers for spans, metrics, and logs.
- A controlled mock OTLP receiver or test collector for transport and compatibility tests.
- Telemetry-disabled and telemetry-enabled configurations, including invalid/missing configuration behavior.
- Exporter initialization, shutdown, and timeout behavior.
- Export failure that leaves the business operation successful and lifecycle state unchanged.
- Bounded queue, drop policy, batch, and timeout behavior under simulated failure.
- Structured log field presence, trace/span correlation, redaction of secrets, and sanitization of untrusted input.
- Metric cardinality conventions, including rejection of forbidden high-cardinality attributes.
- Trace context propagation and `correlation_id`/`causation_id` preservation through asynchronous messaging.
- No secret or cross-project credential leakage in exported telemetry or diagnostics.
- Static or import-boundary checks proving no domain dependency on telemetry vendors.
- Compatibility with an external OTLP collector via the mock receiver, not a live installation.
- `openspec validate add-control-plane-observability --strict` and `openspec validate --specs --strict`.

## Dependency and sequencing verification

Repository evidence supports the proposed sequence. `add-control-plane-observability` depends on `add-control-plane-orchestration` (contracts, correlation, Outbox/Inbox) and on the existing foundations (`configuration-profile-registry`, `actor-identity`, `platform-security-governance`, `deployment-and-operations`, ADR-0002). It has no dependency on `add-restricted-execution-provisioning`, `add-github-governance-integration`, `add-local-compose-deployment`, or `add-ci-release-distribution`, and none of those depends on this change, so placing it immediately after orchestration remains a valid topological order and creates no new cycle:

1. `enforce-project-lifecycle-boundaries`
2. `enforce-association-integrity`
3. `add-control-plane-orchestration`
4. `add-control-plane-observability`
5. `add-restricted-execution-provisioning`
6. `enforce-audit-durability-and-verification`
7. `coordinate-deassociation-cleanup-after-commit`
8. `add-spec-synchronization`
9. `add-github-governance-integration`
10. `add-local-compose-deployment`
11. `add-ci-release-distribution`
12. `add-contribution-workflow-enforcement`

The relative order of 4 and 5 is an implementation convenience (establish shared instrumentation before provisioning adds its boundaries), not a hard dependency. No change to another capability's artifacts is required to preserve the acyclic graph.

## Risks / Trade-offs

- [Telemetry adds latency or memory pressure] → Use asynchronous batched processors, bounded queues, and timeouts; never instrument on the business-critical path with synchronous export.
- [Export outage becomes a business outage] → Isolate all exporter errors at the boundary and keep telemetry optional and non-blocking.
- [Cardinality blow-up] → Ban high-cardinality metric dimensions and keep identifiers in traces/logs.
- [Secrets or cross-project data leak through telemetry] → Redact at the log boundary, use secret references for exporter credentials, and never place values in resource, metric, or span attributes.
- [Vendor lock-in through convenience APIs] → Instrument against OpenTelemetry and the OTLP protocol only; keep domain and application contracts vendor-free.
- [Orphaned local collector assumptions] → Document the collector as external; treat a bundled local collector as future, separately scoped work.
- [Sampling hides failures] → Keep the sampler simple, document its limits, and retain error/failure context where the SDK supports it.
- [Diagnostics amplify load] → Separate diagnostics from health, avoid recursive self-instrumentation, and keep diagnostic surfaces authorized and bounded.
- [Default-disabled telemetry is forgotten] → Surface invalid or missing configuration in diagnostics and logs so operators can detect it.

## Migration Plan

1. Define the telemetry configuration contract and validate it against external configuration and secret references.
2. Introduce the shared telemetry provider, resource attributes, propagation, redaction, and enabled/disabled lifecycle.
3. Instrument API, application, persistence, messaging, and orchestration boundaries under the shared conventions.
4. Add structured log correlation and the secret/untrusted-input redaction layer.
5. Add metrics for the MVP scope using bounded attributes and the agreed naming.
6. Add exporter diagnostics, health separation, bounded buffering, and shutdown behavior.
7. Validate with in-process exporters and a mock OTLP receiver, then confirm external collector compatibility.
8. No data migration is required; telemetry is additive and disabled by default.
9. Rollback is configuration-only: disable telemetry or remove the OTLP endpoint; business behavior is unchanged.

## Open Questions

None that affect the specifications, approach, or task breakdown. Exact metric names and attribute enumerations within the agreed conventions are implementation details finalized during implementation.
