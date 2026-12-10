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

The deployment profile SHALL keep distinct boundaries for Control Plane services, the orchestration runtime, the restricted provisioner, execution containers, PostgreSQL persistence, workspace and temporary execution data, credentials and secrets, and logs and operational data.

#### Scenario: Inspecting the deployment

- **WHEN** an operator inspects the deployment bundle
- **THEN** it identifies each of these components, its persistent or temporary storage, and the networks it uses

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

The deployment assets SHALL declare the platform version, bundle version, database schema versions, and configuration schema version.

#### Scenario: Checking compatibility

- **WHEN** an operator selects a target release
- **THEN** the bundle and release record identify the compatible platform image and configuration schema

### Requirement: Deployment portability

The deployment SHALL preserve the same logical component contracts for local, VPS, and cloud profiles while isolating environment-specific storage, networking, authentication, secrets, backup, administration, and capacity configuration.

#### Scenario: Moving to a remote environment

- **WHEN** an operator deploys a supported release to a VPS or cloud environment
- **THEN** the deployment uses the same component contracts and versioned assets with environment-specific operational configuration
