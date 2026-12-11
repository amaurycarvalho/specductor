# Spec Delta

## Purpose

Adds unprivileged runtime profiles, local-only network exposure, privilege-independent persistence, runtime selection, and compatibility evidence requirements to the deployment-and-operations contract.

## ADDED Requirements

### Requirement: Supported container runtime profiles

The platform SHALL support local operation with Docker Rootless on Linux, conventional Docker Engine on Linux with an authorized daemon connection, and Docker Desktop on Windows and macOS. It SHALL NOT claim runtime compatibility for a profile without recorded runtime evidence.

#### Scenario: Docker Rootless on Linux

- **WHEN** a Linux user has a running Docker Rootless daemon and the documented host prerequisites are met
- **THEN** the operator can use the documented local deployment commands without host root, `sudo`, or `docker` group membership

#### Scenario: Authorized conventional Docker Engine

- **WHEN** a Linux user has an explicitly authorized connection to a conventional Docker Engine daemon
- **THEN** the operator can use the documented local deployment commands through that connection

#### Scenario: Docker Desktop

- **WHEN** a Windows or macOS user has Docker Desktop running with Linux-container support
- **THEN** the operator can use the documented local deployment commands without Linux host root or `docker` group configuration

#### Scenario: Unverified runtime profile

- **WHEN** a supported runtime profile has no recorded runtime evidence
- **THEN** documentation and review identify it as unverified and do not report runtime compatibility

### Requirement: Runtime host prerequisites

Documentation SHALL state that access to a suitable container runtime daemon remains a host prerequisite. It SHALL state that Docker Rootless depends on host configuration, including subordinate UID/GID mappings and resource-limit support.

#### Scenario: Missing host prerequisites

- **WHEN** a runtime profile's host prerequisites are not met
- **THEN** documentation identifies the missing prerequisite rather than implying that the project grants daemon access or host privileges

### Requirement: Local-only service network exposure

Every local-only platform service, including PostgreSQL, RabbitMQ, Hermes, and future local-only administrative services, SHALL publish host ports only on loopback. Static configuration validation SHALL inspect every published port and SHALL reject a binding that is not loopback or that uses a privileged host port.

A service that requires non-loopback exposure SHALL NOT be treated as a local-only service and SHALL require an explicit deployment policy.

#### Scenario: Inspecting local-only service ports

- **WHEN** a reviewer inspects the local deployment configuration
- **THEN** every published host address is loopback and every host port is unprivileged

#### Scenario: Adding a local-only service

- **WHEN** a local-only service is added or changed with a non-loopback or privileged host binding
- **THEN** static configuration validation fails

#### Scenario: Requesting remote access

- **WHEN** a component requires exposure beyond loopback
- **THEN** it is excluded from the local-only profile and requires an explicit deployment policy rather than a default binding

### Requirement: Privilege-independent persistent storage

Local service persistence SHALL use named volumes or another runtime-managed storage mechanism that does not require host directory ownership changes. Service initialization, restart, and persistence SHALL be validated for each runtime profile claimed as supported. Compatibility changes SHALL preserve existing persistent data and SHALL NOT alter or delete existing volumes during validation.

#### Scenario: Initializing a fresh named volume

- **WHEN** a local service starts with a fresh named volume
- **THEN** the official image initialization establishes the required container ownership without requiring a host directory ownership change

#### Scenario: Restarting with persistent data

- **WHEN** a local service with a named volume restarts
- **THEN** its persistent data and required in-container identities survive the restart

#### Scenario: Preserving existing data

- **WHEN** a compatibility change is applied to an existing local deployment
- **THEN** existing named volumes and their persistent data are preserved

#### Scenario: Changing the runtime daemon

- **WHEN** an operator moves between separate rootful and rootless daemon storage roots
- **THEN** the deployment does not assume that volumes are shared and uses the documented backup and restore path

### Requirement: Runtime selection and Compose compatibility

Docker CLI and Compose selection SHALL be consistent across Makefile targets and supporting scripts. Documentation SHALL describe Docker context and `DOCKER_HOST` behavior accurately for each Compose version and SHALL state Compose v1 and v2 limitations explicitly.

#### Scenario: Selecting the Docker CLI and Compose executable

- **WHEN** a Makefile target or supporting script invokes the container runtime
- **THEN** it uses the documented Docker CLI and Compose selection, and any intentional exception is documented

#### Scenario: Using Docker contexts or DOCKER_HOST

- **WHEN** an operator selects a rootless or conventional daemon
- **THEN** the documentation explains the supported context or `DOCKER_HOST` selection for the Compose version in use

### Requirement: Resource-limit enforcement claims

The platform SHALL NOT claim CPU or memory enforcement when `deploy.resources.limits` is ignored in non-Swarm operation. Documentation SHALL identify the supported enforcement path and SHALL distinguish rootless cgroup v2 and systemd user-delegation prerequisites from actual enforcement.

#### Scenario: Using Compose v1

- **WHEN** Compose v1 is used and `deploy.resources.limits` would be ignored outside Swarm mode
- **THEN** the documentation identifies the limitation and the supported enforcement path instead of claiming CPU or memory enforcement

#### Scenario: Applying rootless resource limits

- **WHEN** rootless execution declares resource limits
- **THEN** the documentation states the cgroup v2 and systemd user-delegation prerequisites separately from whether the selected Compose and runtime path actually enforces the limits

### Requirement: Compatibility evidence levels

The platform SHALL separate static architectural validation, configuration validation, conventional-runtime verification, rootless runtime verification, and Docker Desktop runtime verification. Each claimed compatibility level SHALL have explicit recorded evidence and testable acceptance criteria.

The absence of a runtime environment SHALL NOT be represented as successful runtime verification.

#### Scenario: Static validation only

- **WHEN** only static tests and configuration checks are available
- **THEN** the recorded result identifies static and configuration validation only and makes no runtime compatibility claim

#### Scenario: Rootless runtime unavailable

- **WHEN** no Docker Rootless daemon is available
- **THEN** rootless runtime verification is recorded as pending or unavailable rather than successful

#### Scenario: Claiming runtime compatibility

- **WHEN** documentation or a release claims compatibility with a runtime profile
- **THEN** recorded runtime evidence covers service startup, health, initialization, restart, persistence, and the applicable integration tests for that profile

#### Scenario: Evidence after a compatibility change

- **WHEN** a compatibility-relevant component changes
- **THEN** the affected runtime evidence is revalidated before the compatibility claim is retained
