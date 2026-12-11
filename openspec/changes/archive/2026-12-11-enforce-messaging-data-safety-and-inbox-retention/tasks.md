# Tasks

## 1. Payload schema and minimization

- [x] 1.1 Define permitted message and runtime event payload schemas and allowlisted fields by message type; verify unpermitted fields are rejected or removed.
- [x] 1.2 Define and apply data-minimization rules so unneeded permitted fields are not persisted; verify safe persistence rules for runtime events.
- [x] 1.3 Define known sensitive fields and a bounded value-pattern redaction layer for permitted payloads; verify matching values are rejected or redacted.
- [x] 1.4 Apply redaction consistently to persisted event payloads, audit metadata, and diagnostic output; verify secrets are not persisted or logged.
- [x] 1.5 Document the limitations of heuristic value detection, the permitted-field approach, and producer responsibilities.

## 2. Inbox special paths

- [x] 2.1 Make unsupported-schema delivery recording idempotent under duplicate delivery; verify no duplicate-key crash.
- [x] 2.2 Make unauthorized delivery recording idempotent under duplicate delivery; verify no duplicate-key crash and no payload processing.
- [x] 2.3 Add tests for duplicate supported, unsupported, and unauthorized deliveries.

## 3. Retention

- [x] 3.1 Define Inbox retention and cleanup policy with a window that preserves replay protection and audit requirements.
- [x] 3.2 Implement cleanup with boundary tests proving it does not remove records needed for duplicate protection or evidence.

## 4. Validation

- [x] 4.1 Run the messaging data-safety and retention tests and verify they pass.
- [x] 4.2 Run strict OpenSpec validation for this change.
