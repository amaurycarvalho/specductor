# Spec Delta

## Purpose

Defines the trusted authorization boundary that permits privileged administrative and audit lookups of project records, so that ordinary lookup cannot be escalated into privileged access by caller-supplied input or an unverified actor context.

## ADDED Requirements

### Requirement: Privileged project lookup requires trusted authorization

The platform SHALL authorize privileged administrative and audit lookup of project records through the Control Plane authentication and authorization boundary, and SHALL treat privileged lookup as an operation distinct from ordinary lookup.

#### Scenario: Trusted authorization decision

- **WHEN** an administrative or audit caller requests privileged project lookup
- **THEN** the Control Plane authorization boundary produces a decision that identifies the authenticated actor and the privileged scope and operation

#### Scenario: Distinct privileged operation

- **WHEN** a privileged lookup is performed
- **THEN** it is invoked through a distinct application operation rather than an ordinary lookup with an added flag or parameter

### Requirement: Privilege cannot be self-asserted

The authorization decision for privileged lookup SHALL originate from a trusted authentication and authorization mechanism, and SHALL NOT be derived from a caller-supplied parameter, flag, scope string, or an unverified or fabricated `ActorContext`.

#### Scenario: Arbitrary parameter or scope string

- **WHEN** a caller supplies a parameter, flag, or scope string to request privileged access
- **THEN** the platform does not treat it as authorization

#### Scenario: Fabricated actor context

- **WHEN** a caller supplies an `ActorContext` that is not backed by a trusted authorization decision
- **THEN** the platform does not treat the actor context as authentication or authorization and denies privileged access

### Requirement: Privileged access and denial are audited

The platform SHALL record authorized privileged project lookups and denied privileged lookup attempts through the `audit-trail` contract, with the actor context and correlation identifiers, without redefining the audit record contract.

#### Scenario: Authorized privileged access audited

- **WHEN** a privileged project lookup is authorized and performed
- **THEN** the access is recorded through the audit-trail contract

#### Scenario: Denied privileged access audited

- **WHEN** a privileged project lookup is denied
- **THEN** the denial is recorded through the audit-trail contract

### Requirement: Project registration consumes, not evaluates, authorization

Project registration SHALL consume the trusted authorization decision and SHALL NOT authenticate actors or evaluate authorization policy, and this security-governance capability SHALL remain the normative owner of the privileged lookup authorization contract.

#### Scenario: Consuming the decision

- **WHEN** project registration performs a privileged lookup
- **THEN** it enforces the Control Plane authorization decision rather than implementing authentication or policy evaluation itself
