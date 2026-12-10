# Tasks

## 1. Audit record and persistence

- [x] 1.1 Define the audit record envelope with event identifier, entity type and identifier, action, actor context, timestamp, outcome, `correlation_id`, and contextual metadata; verify every required field is present on write.
- [x] 1.2 Implement append-only persistence owned by the Control Plane; verify no normal code path updates or deletes audit records.
- [x] 1.3 Ensure required audit fields never contain secret values or credentials; verify sensitive values are redacted or referenced only.

## 2. Attribution, correlation, and outcomes

- [x] 2.1 Attribute every audit record to the shared actor contract, including system and service actors; verify an attributable action with no actor records an accountability failure instead of an anonymous origin.
- [x] 2.2 Link audit records to the originating operation by `correlation_id` and enforce idempotency on retries; verify a retried operation does not append a duplicate event.
- [x] 2.3 Record failed audited operations with outcome and failure context; verify an audit-write failure is recorded as an incident rather than silently dropped.

## 3. Visibility, retention, and preservation

- [x] 3.1 Implement policy-authorized audit queries that can include records for archived or removed entities; verify unauthorized queries are denied and recorded.
- [x] 3.2 Apply retention and preservation behavior per `docs/misc/data-retention-and-recovery.md`; verify audit records for a removed project remain available to authorized audit queries.
- [x] 3.3 Keep audit records separate from application logs and execution logs; verify governed actions produce audit records under separate retention.

## 4. Validation

- [x] 4.1 Add automated tests for append-only behavior, actor attribution, correlation and idempotency, failed outcomes, visibility, and preservation after removal; verify the suite passes.
- [x] 4.2 Run `openspec validate add-audit-trail --strict` and verify the change validates.
