# Spec Delta

## ADDED Requirements

### Requirement: Runtime adapters fail closed before homologation

An orchestration adapter SHALL NOT report a successful dispatch, simulated runtime reference, or execution acceptance for a runtime capability that has not been homologated.

#### Scenario: Unverified dispatch capability

- **WHEN** dispatch is attempted through an adapter whose runtime dispatch capability is unverified
- **THEN** the adapter fails explicitly without returning an accepted result or fabricated runtime reference

#### Scenario: Translation-only adapter

- **WHEN** an adapter is operating in translation-only mode
- **THEN** it translates the platform contract without claiming runtime acceptance or completion

### Requirement: Runtime capability gating

Runtime capabilities SHALL be enabled only when the homologation record marks them verified for the pinned runtime version, and all other capabilities SHALL remain disabled.

#### Scenario: Verified capability

- **WHEN** a capability is verified with evidence for the pinned runtime
- **THEN** the adapter may use that capability

#### Scenario: Unsupported capability

- **WHEN** dispatch, cancellation, approval, event delivery, or recovery is requested for an unverified capability
- **THEN** the adapter reports an explicit unsupported-capability error and the Control Plane records the failure

### Requirement: No simulated runtime success

Adapter tests SHALL NOT treat a fabricated or in-memory acceptance as evidence of runtime success.

#### Scenario: Test double isolation

- **WHEN** a recording or simulated adapter is used
- **THEN** it is confined to tests and is not available as a production adapter implementation

#### Scenario: Homologation evidence

- **WHEN** a capability is claimed as supported
- **THEN** the claim is backed by actual runtime evidence, not a simulated adapter result
