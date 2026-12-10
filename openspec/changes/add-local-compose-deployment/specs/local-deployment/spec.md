# Spec Delta

## Purpose

Defines the runnable local Docker Compose deployment profile, its operations, and its release compatibility metadata.

## ADDED Requirements

### Requirement: Runnable versioned deployment

The release SHALL provide a Docker Compose profile and matching deployment bundle that start a supported release without cloning the source repository.

#### Scenario: Starting from a release bundle

- **WHEN** an operator retrieves a deployment bundle for a supported release
- **THEN** the operator can start the documented Compose profile using the bundle and an external configuration

### Requirement: Defined services and storage

The deployment profile SHALL define the Control Plane service, the execution provisioner service, PostgreSQL, persistent volumes, and documented networks.

#### Scenario: Inspecting the deployment

- **WHEN** an operator inspects the deployment bundle
- **THEN** it lists each service, its persistent storage, and the networks it uses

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
