# Spec Delta

## ADDED Requirements

### Requirement: Trusted execution authorization decision

The Control Plane security-governance boundary SHALL produce a trusted authorization decision for an execution operation that identifies the authenticated actor, project scope, operation, authorized capabilities, and decision outcome.

#### Scenario: Authorized execution operation

- **WHEN** an actor requests an execution operation covered by policy
- **THEN** the security-governance boundary produces a decision covering that actor, project, operation, and capability set

#### Scenario: Denied execution operation

- **WHEN** an actor lacks permission, project scope, or an authorized capability
- **THEN** the security-governance boundary denies the operation and the denial is auditable

### Requirement: Trusted execution authorization policy source

The Control Plane SHALL evaluate execution authorization against authoritative project-scoped actor permissions and capability policy data owned under the `platform-security-governance` contract, and SHALL NOT derive them from the request being authorized.

#### Scenario: Project-scoped permission

- **WHEN** an actor requests an execution operation for a project
- **THEN** the decision is based on the actor's persisted permission for that project and operation

#### Scenario: Policy data unavailable

- **WHEN** authoritative authorization policy data cannot be read
- **THEN** the decision fails closed

### Requirement: Policy administration and bootstrap are authorized

Authorization policy administration and bootstrap SHALL require an explicitly authorized administrative operation and SHALL NOT be possible through an ordinary execution or messaging caller.

#### Scenario: Ordinary caller updates policy

- **WHEN** an execution or messaging caller attempts to create or change trusted policy
- **THEN** the platform rejects the operation and records the denial

#### Scenario: Authorized bootstrap

- **WHEN** an authorized administrative bootstrap installs project-scoped permissions and capability policy
- **THEN** the policy becomes available to the trusted authorization boundary

### Requirement: Identity and decision separation

Human or agent actor identity, authenticated internal service identity, authorization decisions, and runtime-reported identity or event metadata SHALL remain distinct, and no one SHALL be treated as proof of another.

#### Scenario: Actor context is not authentication

- **WHEN** a structurally valid `ActorContext` is presented without a trusted identity or authorization decision
- **THEN** the platform does not treat it as authenticated identity or project authorization

#### Scenario: Service identity is not an actor decision

- **WHEN** a trusted internal service publishes a message
- **THEN** its service identity authorizes the transport operation but does not grant project actor permissions

#### Scenario: Runtime report is untrusted

- **WHEN** the Control Plane receives a runtime-reported identity or event through an authenticated service connection
- **THEN** it validates correlation, authorization context, execution binding, and permitted state transition before acting

### Requirement: Execution authorization decisions cannot be self-asserted

Execution authorization SHALL NOT be derived from a caller-supplied capability set, policy claim, scope string, flag, or an unverified `ActorContext`.

#### Scenario: Caller supplies policy capabilities

- **WHEN** a caller includes policy or capability claims in a request
- **THEN** the Control Plane does not treat them as the authorization source

#### Scenario: Structurally valid actor context

- **WHEN** a request carries a structurally valid `ActorContext` without a trusted decision
- **THEN** the Control Plane does not treat the actor context as proof of authorization

### Requirement: Messaging authorization is fail-closed

The platform SHALL require a trusted producer decision before publishing a message and a trusted consumer decision before processing one, and SHALL deny publication or consumption when no decision is available.

#### Scenario: Missing messaging policy

- **WHEN** a messaging operation has no configured trusted authorization policy
- **THEN** the operation fails closed rather than allowing the publish or consume

#### Scenario: Message cannot grant authority

- **WHEN** a message asserts an actor, capability, approval, or scope not established by a trusted decision
- **THEN** the Control Plane does not treat the message as granting authority and records the denied attempt
