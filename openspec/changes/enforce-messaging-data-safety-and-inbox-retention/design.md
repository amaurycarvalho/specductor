# Design

## Context

The messaging contract currently rejects known sensitive keys but not sensitive values, runtime event payloads are stored raw, and special Inbox paths do not guard duplicates. There is no Inbox cleanup.

## Decisions

### 1. Schema validation, allowlisting, and minimization first

Define permitted message and runtime event payload schemas and allowlist fields by message type. Reject or discard unpermitted fields and do not persist data that execution, audit, or diagnostics do not need. Schema validation and minimization are the primary controls; redaction is a secondary defense.

### 2. Known-field redaction and explicit limits

Define known sensitive fields and a bounded set of value patterns for common credential forms. Reject or redact matching values before persistence. Do not claim comprehensive secret detection; document false negatives and require producers to avoid sending secrets.

### 3. Shared redaction

Use one redaction implementation for permitted message payloads, event persistence, audit metadata, and diagnostic output. Event payloads are redacted at ingestion, not only at read time.

### 3. Special-path idempotency

Unsupported-schema and unauthorized deliveries record a consumer-specific Inbox identity or handle duplicate-key conflicts idempotently. They never crash the consumer on redelivery.

### 4. Inbox retention

Retain Inbox records for at least the maximum replay-protection window and any audit-support period. Cleanup is explicit and tested against duplicate-delivery and audit requirements. Inbox retention does not replace execution history.

## Risks / Trade-offs

- [Redaction false negatives] -> Document limits and keep producers responsible for not emitting secrets.
- [Retention vs replay protection] -> Choose a window longer than the maximum retry/redelivery period and test cleanup boundaries.
- [Redaction overhead] -> Apply at ingestion and keep the policy bounded.
