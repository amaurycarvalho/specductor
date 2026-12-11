# Spec Delta

## ADDED Requirements

### Requirement: Schema-validated and minimized message payloads

The platform SHALL validate message and runtime event payloads against permitted schemas, allowlist permitted fields, and minimize persisted data before applying redaction or persistence.

#### Scenario: Unpermitted field

- **WHEN** a message or runtime event contains a field outside the permitted schema
- **THEN** the field is rejected or removed before persistence or logging

#### Scenario: Data minimization

- **WHEN** a permitted field is not needed for execution, audit, or diagnostics
- **THEN** the platform does not persist it

### Requirement: Sensitive-data redaction for messages and events

The platform SHALL reject or redact known sensitive fields and defined sensitive value patterns in permitted payloads, and SHALL document that heuristic value detection cannot guarantee detection of every secret.

#### Scenario: Known sensitive field

- **WHEN** a permitted payload contains a known sensitive field
- **THEN** the value is rejected or redacted before persistence or logging

#### Scenario: Defined sensitive value pattern

- **WHEN** a payload value matches a defined sensitive-value pattern
- **THEN** the value is rejected or redacted according to policy

#### Scenario: Redaction limits

- **WHEN** redaction cannot reliably classify a value
- **THEN** the platform does not claim comprehensive secret detection and follows the documented safe handling rule

### Requirement: Consistent audit and diagnostic redaction

Redaction applied to message payloads SHALL be consistent with audit metadata and diagnostic persistence so secrets do not reach logs, events, or audit records.

#### Scenario: Diagnostic event persistence

- **WHEN** an unmapped or malformed runtime event is persisted as diagnostic evidence
- **THEN** its payload is redacted under the same policy before storage

### Requirement: Idempotent special-path Inbox delivery

Duplicate delivery of supported, unsupported-schema, and unauthorized messages SHALL be handled idempotently without crashing the consumer or repeating business effects.

#### Scenario: Duplicate unsupported message

- **WHEN** an unsupported-schema message is delivered again
- **THEN** the consumer recognizes the prior handling and does not raise a duplicate-key failure

#### Scenario: Duplicate unauthorized message

- **WHEN** an unauthorized message is delivered again
- **THEN** the consumer records or acknowledges it idempotently and does not process the payload

### Requirement: Inbox retention and cleanup

The platform SHALL define an Inbox retention and cleanup policy that preserves replay protection for the required delivery window and does not delete evidence required by audit or execution history.

#### Scenario: Retention window

- **WHEN** Inbox records are older than the configured retention window
- **THEN** cleanup removes them only after the replay-protection and audit requirements are satisfied

#### Scenario: Cleanup safety

- **WHEN** cleanup runs
- **THEN** it does not remove records that still protect against duplicate business effects or that support required audit evidence
