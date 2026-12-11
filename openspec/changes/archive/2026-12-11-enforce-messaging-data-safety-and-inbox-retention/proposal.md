# Proposal

## Why

Message payload checking is key-name-only, runtime event payloads are persisted without redaction, unsupported or unauthorized Inbox delivery paths can crash on duplicates, and there is no Inbox retention/cleanup policy. This is **MEDIUM-04**, **MEDIUM-05**, and **LOW-06**.

## What Changes

- Prioritize payload schema validation, allowlisting, and data minimization over heuristic secret detection.
- Define permitted runtime event payload fields and safe persistence rules.
- Redact known sensitive fields and apply consistent audit/diagnostic redaction.
- Make duplicate handling idempotent for supported, unsupported, and unauthorized deliveries.
- Define Inbox retention and cleanup that preserves replay protection and audit requirements.
- Document the explicit limitations of value-based secret detection and never claim comprehensive secret detection.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `messaging-infrastructure`: Adds sensitive-data redaction, idempotent special-path delivery handling, and Inbox retention/cleanup requirements.

## Impact

Affected code: messaging contract redaction, Inbox processing, event persistence, retention/cleanup, tests. Depends on `add-control-plane-orchestration` baseline and `complete-messaging-backed-orchestration` for consumer boundaries. Blocks archiving `add-control-plane-orchestration`: no independently, but required for messaging safety.
