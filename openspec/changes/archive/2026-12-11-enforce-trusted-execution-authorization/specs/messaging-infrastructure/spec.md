# Spec Delta

## MODIFIED Requirements

### Requirement: Messaging authorization and security boundaries

The platform SHALL require the producer to be authorized to publish and the consumer to validate each message against current platform state and applicable policy, SHALL NOT let a message grant permissions or approvals, and SHALL use least-privilege broker credentials and internal-only broker interfaces.

#### Scenario: Message cannot grant permission

- **WHEN** a message asserts a capability, approval, or authorization the Control Plane has not granted
- **THEN** the Control Plane does not treat the message as granting it and records the attempt

#### Scenario: Least-privilege broker access

- **WHEN** platform components connect to the broker
- **THEN** each uses scoped credentials and permissions rather than a single unrestricted broker account

#### Scenario: Restricted broker exposure

- **WHEN** the initial deployment is configured
- **THEN** the broker's messaging and management interfaces remain on the internal platform network and are not exposed publicly by default

#### Scenario: Missing producer or consumer decision

- **WHEN** a producer or consumer has no trusted authorization policy configured
- **THEN** publication or consumption fails closed

#### Scenario: Trusted service identity

- **WHEN** a platform component publishes or consumes a message
- **THEN** its authenticated internal service identity and permitted message operations are validated independently of any actor identity in the payload

#### Scenario: Message payload cannot grant identity or authority

- **WHEN** a message payload supplies or claims a producer, actor, service, capability, approval, or scope
- **THEN** the Control Plane does not treat the payload as establishing identity or authority
