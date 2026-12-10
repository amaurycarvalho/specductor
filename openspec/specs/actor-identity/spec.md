# actor-identity Specification

## Purpose

Defines a minimum actor context that identifies and attributes the initiator of a Control Plane operation without implementing authentication, authorization policy, or user management.

## Requirements

### Requirement: Minimum actor context

Every attributable Control Plane operation SHALL carry an actor context with `actor_id`, `actor_type`, `actor_source`, and `authorization_context`.

#### Scenario: Recording an operation initiator

- **WHEN** the Control Plane performs an attributable operation
- **THEN** it captures an actor context containing `actor_id`, `actor_type`, `actor_source`, and `authorization_context`

#### Scenario: Stable actor identity

- **WHEN** the same actor initiates multiple operations
- **THEN** each operation records the same stable `actor_id`

### Requirement: Actor types

The actor type SHALL be one of `human`, `system`, or `service`, and each type SHALL be distinguishable in recorded actor context.

#### Scenario: Human-initiated operation

- **WHEN** a human administrator initiates an operation
- **THEN** the recorded actor type is `human`

#### Scenario: System-initiated operation

- **WHEN** a platform component initiates an operation on its own schedule
- **THEN** the recorded actor type is `system`

#### Scenario: Service-initiated operation

- **WHEN** a registered platform service initiates an operation
- **THEN** the recorded actor type is `service`

### Requirement: Actor identification is not authorization

Actor identification SHALL NOT grant permission; the Control Plane SHALL remain solely responsible for authorization decisions.

#### Scenario: Identified but unauthorized actor

- **WHEN** an identified actor requests an operation it is not authorized to perform
- **THEN** the Control Plane denies the operation and records the denial

#### Scenario: Identity is not a capability

- **WHEN** an operation receives a valid actor context
- **THEN** the platform does not treat that context as proof of any capability or approval

### Requirement: The contract does not authenticate

The actor contract SHALL validate and represent actor context and SHALL NOT authenticate the actor; deserializing an actor context SHALL NOT be treated as proof of identity, trust, or authorization.

#### Scenario: Deserialization is not authentication

- **WHEN** an actor context is deserialized from external data
- **THEN** the platform does not treat the result as an authenticated or trusted actor

#### Scenario: Structural validation only

- **WHEN** the contract validates an actor context
- **THEN** it confirms structural validity and does not verify the actor's identity

### Requirement: Trusted establishment of system and service actors

The contract SHALL NOT be exposed as an unauthenticated external input for establishing trusted actors, and establishing `system` or `service` actors SHALL be the responsibility of trusted Control Plane boundaries.

#### Scenario: Untrusted external submission

- **WHEN** an untrusted external caller supplies a `system` or `service` actor
- **THEN** the platform does not accept it as a trusted actor through this contract

#### Scenario: Trusted internal origin

- **WHEN** a trusted Control Plane boundary establishes a `system` or `service` actor
- **THEN** the actor context records that trusted origin

### Requirement: No privilege from descriptive actor fields

No privilege or authorization decision SHALL be derived solely from `actor_type`, `actor_source`, or any other descriptive actor field; authorization remains the responsibility of the Control Plane.

#### Scenario: Actor type is not permission

- **WHEN** an actor context has type `system` or `service`
- **THEN** that type alone does not grant any capability, permission, or approval

#### Scenario: Policy is still evaluated

- **WHEN** an operation carries a privileged-looking actor type
- **THEN** the Control Plane still evaluates authorization policy before allowing the operation

### Requirement: Actor context propagation

The Control Plane SHALL propagate the originating actor context across asynchronous operations, including work carried through the platform messaging contract.

#### Scenario: Asynchronous follow-up

- **WHEN** an operation is carried across an asynchronous platform message
- **THEN** the originating actor context is available to the consumer for authorization and attribution

### Requirement: System actor attribution

A system-generated operation SHALL carry an identifiable `system` actor rather than an empty or implicit origin.

#### Scenario: Scheduled system work

- **WHEN** the platform performs scheduled or automatic work
- **THEN** the recorded actor context identifies a specific `system` actor

### Requirement: Missing or invalid actor context

For operations that require accountability, the Control Plane SHALL reject or explicitly quarantine missing, incomplete, or invalid actor context rather than recording the operation with an anonymous origin.

#### Scenario: Missing actor context

- **WHEN** an attributable operation arrives without actor context
- **THEN** the Control Plane rejects or quarantines it and records the failure

#### Scenario: Invalid actor type

- **WHEN** an operation supplies an actor type outside `human`, `system`, or `service`
- **THEN** the Control Plane rejects the actor context as invalid
