# Spec Delta

## Purpose

Defines the runnable local Docker Compose deployment profile, its service separation, data treatment, operations, and release compatibility metadata.

## ADDED Requirements

### Requirement: Runnable versioned deployment

The release SHALL provide a Docker Compose profile and matching deployment bundle that start a supported release without cloning the source repository.

#### Scenario: Starting from a release bundle

- **WHEN** an operator retrieves a deployment bundle for a supported release
- **THEN** the operator can start the documented Compose profile using the bundle and an external configuration

### Requirement: Preserved Control Plane and Execution Plane boundaries

The deployment profile SHALL keep distinct boundaries for Control Plane services, the orchestration runtime, the restricted provisioner, execution containers, PostgreSQL persistence, the RabbitMQ broker, workspace and temporary execution data, credentials and secrets, and logs and operational data.

#### Scenario: Inspecting the deployment

- **WHEN** an operator inspects the deployment bundle
- **THEN** it identifies each of these components, its persistent or temporary storage, and the networks it uses

### Requirement: RabbitMQ broker service

The deployment SHALL run RabbitMQ as a separate service using a pinned image reference and digest recorded in deployment compatibility metadata, SHALL record the required broker version in release compatibility metadata, and SHALL NOT embed the broker in the platform image or require a custom broker image without a concrete justification.

#### Scenario: Inspecting the deployment

- **WHEN** an operator inspects the deployment bundle
- **THEN** it identifies RabbitMQ as a distinct service with a pinned image and documented platform compatibility

#### Scenario: Broker is not embedded

- **WHEN** the platform image is built and published
- **THEN** it does not contain the RabbitMQ broker

### Requirement: Broker data persistence and lifecycle

The deployment SHALL persist broker state in a dedicated volume so durable exchanges, queues, bindings, and persistent messages survive a container restart, and SHALL keep PostgreSQL as the authoritative platform state rather than treating broker data as authority.

#### Scenario: Restarting the broker

- **WHEN** the RabbitMQ container restarts within the same deployment
- **THEN** durable queues and persistent messages are recovered from the broker data volume

#### Scenario: Broker data loss

- **WHEN** broker data is lost or reset
- **THEN** authoritative platform state is still recovered from PostgreSQL and pending Outbox records can republish required messages

### Requirement: Broker health, startup, and restart behavior

The deployment SHALL define a broker health check and readiness expectation, ordered startup relative to its consumers, and a restart policy, and SHALL NOT require all services to start and remain available simultaneously.

#### Scenario: Starting with dependencies

- **WHEN** the deployment starts
- **THEN** services that depend on the broker wait for its readiness or degrade gracefully, and the broker restarts according to its policy after a failure

### Requirement: Broker network exposure and credentials

The deployment SHALL connect RabbitMQ to the internal platform network for service-to-service communication. It SHALL publish AMQP and management host access only on loopback for local diagnostics and integration tests, SHALL NOT publish those interfaces on non-loopback or public host addresses, and SHALL externalize broker credentials with scoped, least-privilege permissions per platform component.

#### Scenario: Checking broker exposure

- **WHEN** an operator inspects the running deployment
- **THEN** RabbitMQ has internal network connectivity for platform services and any host-published AMQP or management interface is bound only to loopback

#### Scenario: Using scoped credentials

- **WHEN** a platform component connects to the broker
- **THEN** it uses externally supplied, scoped credentials rather than a single shared unrestricted account

### Requirement: Broker unavailability and Outbox recovery

The deployment SHALL keep the platform operating with degraded asynchronous behavior when the broker is unavailable, SHALL persist business state and pending Outbox records in PostgreSQL, and SHALL publish pending Outbox records after the broker becomes available again.

#### Scenario: Broker unavailable at runtime

- **WHEN** RabbitMQ becomes unavailable while the platform is running
- **THEN** authoritative state changes continue to persist and pending Outbox records accumulate

#### Scenario: Broker returns

- **WHEN** RabbitMQ becomes available again
- **THEN** the Outbox publisher delivers the pending messages and consumers resume processing

### Requirement: Broker observability and recovery

The deployment guidance SHALL document how to observe broker availability, queue depth, dead-letter volume, and consumer connectivity without exposing secrets, and how broker data is backed up, restored, or recreated consistent with authoritative state in PostgreSQL.

#### Scenario: Observing broker health

- **WHEN** an operator investigates asynchronous processing problems
- **THEN** they can determine broker availability, queue depth, dead-letter volume, and consumer connectivity without accessing secret values

### Requirement: Orchestration runtime has no container-management privileges

The deployment SHALL run the orchestration runtime without Docker daemon access or `/var/run/docker.sock`, and SHALL route all execution provisioning through the restricted provisioner.

#### Scenario: Attempting to manage containers from the orchestrator

- **WHEN** the orchestration runtime attempts to create or manage an execution container directly
- **THEN** the deployment denies the access and the request goes through the restricted provisioner

### Requirement: PostgreSQL is the official persistence backend

The deployment SHALL use PostgreSQL as the persistence backend from the beginning for platform state and SHALL NOT introduce SQLite as an initial or alternative backend.

#### Scenario: Starting a deployment

- **WHEN** the platform starts from the deployment bundle
- **THEN** it uses PostgreSQL for persistent state and applies ordered migrations

### Requirement: External configuration only

The deployment SHALL obtain environment-specific configuration and secret references externally and SHALL NOT require them inside images or the deployment bundle.

#### Scenario: Deploying the same release twice

- **WHEN** an operator deploys the same release in two environments
- **THEN** each deployment supplies its own external configuration without rebuilding the image or editing the bundle

### Requirement: Health and observability

The deployment SHALL expose documented health signals for the platform and its dependencies and sufficient observability to identify execution status and failures without exposing secrets.

#### Scenario: Detecting an unhealthy dependency

- **WHEN** a dependency such as PostgreSQL becomes unavailable
- **THEN** an authorized operator can determine the degraded health state without accessing secret values

### Requirement: Container lifecycle and service dependencies

The deployment SHALL declare service dependencies, ordered startup, health-gated readiness, and graceful shutdown, and SHALL treat execution containers as ephemeral workloads managed by the provisioner.

#### Scenario: Starting dependent services

- **WHEN** the deployment starts
- **THEN** dependent services wait for their dependencies to become healthy and execution containers remain ephemeral

### Requirement: Backup, restore, and rollback

The deployment guidance SHALL document backup, restore, upgrade, and rollback steps consistent with the versioning policy.

#### Scenario: Rolling back a release

- **WHEN** an operator rolls back to a previous supported release
- **THEN** they follow documented restore and redeploy steps and recover authoritative state

### Requirement: Compatibility metadata

The deployment assets SHALL declare the platform version, bundle version, database schema versions, configuration schema version, and required RabbitMQ broker version.

#### Scenario: Checking compatibility

- **WHEN** an operator selects a target release
- **THEN** the bundle and release record identify the compatible platform image and configuration schema

### Requirement: Deployment portability

The deployment SHALL preserve the same logical component contracts for local, VPS, and cloud profiles while isolating environment-specific storage, networking, authentication, secrets, backup, administration, and capacity configuration.

#### Scenario: Moving to a remote environment

- **WHEN** an operator deploys a supported release to a VPS or cloud environment
- **THEN** the deployment uses the same component contracts and versioned assets with environment-specific operational configuration
