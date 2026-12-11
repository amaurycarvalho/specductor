# Design

## Context

The upstream runtime is `NousResearch/hermes-agent` release `v1.0.2` (commit `750c82d8c6ea29fe0d431cd71d4baef86692eb64`), with the official image digest `sha256:08cb9e4a747055943ab6e7d9c3940c1a622cd032e7bf2f0c63cf9afcb080158a`. The official API server exposes `/health`, `/health/detailed`, `/v1/capabilities`, and Runs endpoints for submission, status, events, stop, approval, and clarification. The image runs application processes as a non-root user and stores mutable state under `/opt/data`.

## Decisions

### 1. Optional profile and isolated network

Hermes runs only under the `hermes` Compose profile on a dedicated network. It has no Docker socket, no backend network access, and only its data volume mounted. The API server is published on loopback for host-run homologation tests. The default environment remains Hermes-free.

### 2. Real API adapter

Use the Hermes HTTP Runs API rather than ACP or the TUI transport. Dispatch submits `POST /v1/runs` with an idempotency key derived from execution and attempt; success requires a returned run identifier. Status, SSE events, stop, approval/clarification, capabilities, and readiness use the documented endpoints. The adapter relies on the existing execution command path owned by `complete-messaging-backed-orchestration` to persist the runtime reference; this change validates that persistence rather than redefining the messaging contract.

### 3. Fail-closed capability gating

The adapter uses the homologation capability record. Unverified capabilities remain disabled. Actual runtime tests enable only verified behavior. Unsupported operations fail explicitly. No simulated runtime acceptance is used.

### 4. Three-dimensional evidence

Evidence separates Control Plane contract implementation, adapter behavior, and actual runtime behavior. Each capability records expected/observed behavior, test reference, pinned version/digest, assumptions, result, limitations, and follow-up. A capability is `verified` only after actual runtime exercise.

### 5. Provider credentials

Real turns require externally supplied provider/model credentials. They are never committed. The explicit homologation command fails fast when required configuration is missing; the standard suite skips the Hermes group and does not report homologation.

### 6. Recovery and cancellation

Actual tests cover Hermes restart, Control Plane restart, communication failure, duplicate/delayed events, cancellation and runtime non-cooperation. The Control Plane remains authoritative for timeout and cancellation outcomes.

## Risks / Trade-offs

- [Provider credentials absent] -> Homologation remains unverified; no simulated substitute.
- [Runtime behavior changes] -> Pin the digest and require a new homologation record for changes.
- [Large image and resources] -> Use explicit resource limits and require provider configuration only for run tests.
- [Approval support uncertain] -> Investigate first; record unsupported/unverified rather than assuming support.

### 7. Messaging boundary ownership

Hermes is not assumed to speak RabbitMQ or access PostgreSQL. The Control Plane and its Hermes Adapter own the messaging boundary. Homologation may only record a different integration if the pinned runtime actually demonstrates and verifies it; otherwise Hermes remains a runtime reached through the adapter.
