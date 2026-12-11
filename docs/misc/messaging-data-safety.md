# Messaging Data Safety and Inbox Retention

- Status: Active
- Scope: Message payload allowlisting, minimization, redaction, Inbox special-path idempotency, and Inbox retention
- Related: `openspec/specs/messaging-infrastructure/spec.md`, `docs/misc/data-retention-and-recovery.md`, `docs/misc/orchestration-messaging.md`

## Purpose

Defines how platform messages, runtime events, persisted execution events, audit metadata, and diagnostic text are constrained before persistence or logging. Schema validation, permitted-field allowlists, and minimization are the primary controls. Redaction is a secondary defense.

## Permitted fields

Message payloads are filtered against a message-type allowlist at envelope construction and reconstruction. Fields outside the allowlist are removed before persistence or publication.

| Message type | Permitted fields |
| --- | --- |
| `execution.requested` | Dispatch contract fields: execution, project, repository, association, workspace and specification references, objective, requested operation, capabilities, timeout, expected response window, approval requirements, correlation, tracing, attempt, schema version |
| `execution.cancellation.requested` | `attempt`, `reason`, `cancellation_id` |
| `execution.timeout.requested` | `attempt`, `reason`, `timeout_id` |
| `workspace.cleanup.requested` | `workspace_reference` |
| `approval.resolved` | `approval_id`, `decision` |
| `audit.event` | Entity identity, action, outcome, phase, occurrence time, and structured metadata |
| Runtime events | Attempt, sequence, reason, result, evidence, runtime reference, source, timeout/cancellation identity, status, observed/deadline timestamps |

Evidence entries permit only artifact reference fields and trusted runtime-report identity fields. Unknown message types permit no payload fields.

## Minimization

Persisted execution event payloads keep only fields needed for execution diagnostics: sequence, reason, result, evidence, runtime reference, source, timeout or cancellation identity, status, and observed or deadline timestamps. Evidence identity fields are dropped after the trusted report context binds them to the execution, attempt, correlation, and runtime report. Session, execution, audit, and evidence records remain the authoritative storage for those identities.

## Redaction

Known sensitive field names are rejected at the message envelope boundary. This includes keys such as passwords, secrets, tokens, credentials, API keys, private keys, and client secrets.

A bounded set of common credential value patterns is redacted wherever structured data is persisted or returned as diagnostic text:

- private-key blocks;
- AWS access keys;
- GitHub and OpenAI-style tokens;
- Slack and bearer tokens;
- JWTs;
- credentials embedded in URLs;
- common password/secret/token assignment forms.

The same redaction implementation is used for message payloads, persisted execution event payloads, audit metadata, audit failure context, and Outbox publication errors. Redaction is recursively bounded to avoid unbounded traversal.

## Limitations

Value-pattern detection is heuristic. It cannot guarantee detection of every secret, every provider token format, encoded or split credentials, secrets hidden inside opaque blobs, or credentials introduced after persistence by another system. The platform does not claim comprehensive secret detection.

Producers are responsible for not placing secrets in message payloads, actor context, objectives, references, reasons, results, audit metadata, or diagnostic text. Credentials must be referenced through an external secret source rather than embedded in platform records.

## Inbox special paths

Unsupported-schema and unauthorized deliveries record a consumer-specific Inbox identity. The insert is idempotent under duplicate delivery:

- first delivery records the identity and rejects the broker delivery to the dead-letter path;
- duplicate delivery finds the existing identity, acknowledges it, and does not record another row, process the payload, or create another dead letter.

Supported deliveries retain the existing consumer identity and duplicate check.

## Inbox retention

Inbox records provide replay protection, not execution history or audit evidence. The default retention window is 30 days. A policy window shorter than 24 hours is rejected. Cleanup deletes only Inbox rows whose `processed_at` is strictly older than the configured cutoff. Records at the boundary and inside the window remain protected.

Cleanup never deletes execution requests, execution sessions, execution events, approvals, audit records, Outbox records, or evidence references. A redelivery after the retention window is outside the replay-protection guarantee and must be handled by the owning consumer's business idempotency or reconciliation.

## Verification

- `tests/unit/test_messaging.py`: permitted-field filtering, value redaction, event minimization.
- `tests/unit/test_execution.py`: persisted event payload redaction and minimization.
- `tests/unit/test_audit.py`: audit key and value redaction.
- `tests/integration/test_messaging_data_safety.py`: duplicate supported, unsupported, and unauthorized deliveries; retention boundary; audit preservation.
