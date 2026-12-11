# Spec Delta

## ADDED Requirements

### Requirement: Local deployment consumes host privilege independence

The local deployment SHALL operate without host administrative privilege, SHALL NOT require `sudo` or mandatory `docker` group membership, and SHALL identify conventional socket access as root-equivalent and Docker Rootless or an equivalent user-managed runtime as the non-privileged option.

#### Scenario: Ordinary user with Docker Rootless

- **WHEN** an ordinary Linux user has access to a running Docker Rootless daemon and the project dependencies are installed
- **THEN** the local deployment commands run without `sudo` and without `docker` group membership

#### Scenario: Authorized conventional Docker runtime

- **WHEN** a user has an explicitly authorized connection to a conventional Docker Engine daemon
- **THEN** the local deployment uses that connection without adding deployment-level privilege escalation

#### Scenario: Documenting root-equivalent socket access

- **WHEN** deployment documentation describes conventional Docker socket access
- **THEN** it states that such access can be root-equivalent and identifies Docker Rootless or an equivalent user-managed runtime as the non-privileged option

### Requirement: Local deployment forbids automatic host-security changes

The local deployment assets, targets, scripts, and setup guidance SHALL NOT automatically modify host permissions, groups, daemon configuration, ownership, or security settings. Insufficient daemon access SHALL fail with guidance instead of changing host security.

#### Scenario: No automatic host-security changes

- **WHEN** the local deployment is installed, configured, started, or validated
- **THEN** it does not automatically change host permissions, groups, daemon configuration, ownership, or security settings

#### Scenario: Insufficient daemon access

- **WHEN** an operation requires daemon access the current user does not have
- **THEN** the operation fails and points to supported access configuration instead of changing host security

### Requirement: Local deployment consumes host privilege exception governance

An exception to host privilege independence in the local deployment SHALL follow the platform-wide exception governance requirement and SHALL NOT introduce a deployment-local exception rule or treat an exception as a default deployment assumption.

#### Scenario: Requesting an exception

- **WHEN** the local deployment cannot satisfy an applicable host privilege requirement
- **THEN** the exception records its justification, scope, affected components or environments, operational consequences, less-privileged alternatives evaluated, and authorized approval

#### Scenario: Unapproved exception

- **WHEN** no authorized approval exists for a proposed deployment exception
- **THEN** the deployment does not treat the exception as permitted

### Requirement: Local deployment consumes platform service containment

Local platform and support services SHALL NOT run privileged, mount the Docker socket, add unnecessary capabilities, use host networking, inject host-specific UID/GID values, or permanently run an application service as root. Official entrypoints and their privilege-dropping behavior SHALL be preserved.

#### Scenario: Inspecting service definitions

- **WHEN** a reviewer inspects a local platform or support service definition
- **THEN** it has no privileged mode, Docker socket mount, unnecessary capability, host networking, host-specific UID/GID injection, or permanent root application process

#### Scenario: Bootstrap followed by privilege drop

- **WHEN** an official image entrypoint starts as the container root identity to initialize state or drop privileges
- **THEN** the long-running application process runs as its intended non-root container identity

### Requirement: Local deployment consumes supported runtime profiles

The local deployment SHALL support Docker Rootless on Linux, conventional Docker Engine on Linux with an authorized daemon connection, and Docker Desktop on Windows and macOS. Documentation SHALL identify daemon access, subordinate UID/GID mappings, cgroup prerequisites, and that Docker Rootless is not the only supported profile.

#### Scenario: Docker Rootless profile

- **WHEN** a Linux user has a running Docker Rootless daemon and the documented host prerequisites are met
- **THEN** the local deployment commands run without host root, `sudo`, or `docker` group membership

#### Scenario: Conventional Docker Engine profile

- **WHEN** a Linux user has an explicitly authorized conventional Docker Engine connection
- **THEN** the local deployment commands use that connection

#### Scenario: Docker Desktop profile

- **WHEN** a Windows or macOS user has Docker Desktop running with Linux-container support
- **THEN** the local deployment commands run without Linux host root or `docker` group configuration

#### Scenario: Unverified runtime profile

- **WHEN** a supported runtime profile has no recorded runtime evidence
- **THEN** documentation and review identify it as unverified

### Requirement: Local deployment consumes local-only network exposure

Every local-only deployment service SHALL publish host ports only on loopback, and static configuration validation SHALL inspect every published port and reject a binding that is not loopback or that uses a privileged host port.

#### Scenario: Inspecting local-only service ports

- **WHEN** a reviewer inspects the local deployment configuration
- **THEN** every published host address is loopback and every host port is unprivileged

#### Scenario: Adding a local-only service

- **WHEN** a local-only service is added or changed with a non-loopback or privileged host binding
- **THEN** static configuration validation fails

#### Scenario: Requesting remote access

- **WHEN** a deployment component requires exposure beyond loopback
- **THEN** it is excluded from the local-only profile and requires an explicit deployment policy

### Requirement: Local deployment consumes privilege-independent persistence

Local deployment persistence SHALL use named volumes or another runtime-managed storage mechanism that does not require host directory ownership changes. Compatibility changes SHALL preserve existing persistent data and SHALL NOT alter or delete existing volumes during validation.

#### Scenario: Initializing a fresh named volume

- **WHEN** a local service starts with a fresh named volume
- **THEN** the official image initialization establishes the required container ownership without a host ownership change

#### Scenario: Restarting with persistent data

- **WHEN** a local service with a named volume restarts
- **THEN** its persistent data and required in-container identities survive the restart

#### Scenario: Changing the runtime daemon

- **WHEN** an operator moves between separate rootful and rootless daemon storage roots
- **THEN** the deployment does not assume that volumes are shared and uses the documented backup and restore path

### Requirement: Local deployment consumes runtime selection and Compose compatibility

Docker CLI and Compose selection SHALL be consistent across deployment targets and supporting scripts. Documentation SHALL describe Docker context and `DOCKER_HOST` behavior for each Compose version and SHALL state Compose v1 and v2 limitations explicitly, including Compose v2-only targets.

#### Scenario: Selecting the Docker CLI and Compose executable

- **WHEN** a deployment target or supporting script invokes the container runtime
- **THEN** it uses the documented Docker CLI and Compose selection, and any intentional exception is documented

#### Scenario: Using Docker contexts or DOCKER_HOST

- **WHEN** an operator selects a rootless or conventional daemon
- **THEN** the documentation explains the supported context or `DOCKER_HOST` selection for the Compose version in use

#### Scenario: Using a Compose v2-only target on Compose v1

- **WHEN** an operator invokes a target that requires Compose `up --wait` on Compose v1
- **THEN** the documentation identifies that target as Compose v2-only and points to the supported Compose v1 path

### Requirement: Local deployment consumes resource-limit enforcement claims

The local deployment SHALL NOT claim CPU or memory enforcement when `deploy.resources.limits` is ignored in non-Swarm operation. Documentation SHALL identify the supported enforcement path and SHALL distinguish rootless cgroup v2 and systemd user-delegation prerequisites from actual enforcement.

#### Scenario: Using Compose v1

- **WHEN** Compose v1 is used and `deploy.resources.limits` would be ignored outside Swarm mode
- **THEN** the documentation identifies the limitation and the supported enforcement path instead of claiming CPU or memory enforcement

#### Scenario: Applying rootless resource limits

- **WHEN** rootless execution declares resource limits
- **THEN** the documentation states the cgroup v2 and systemd user-delegation prerequisites separately from whether the selected Compose and runtime path enforces the limits

### Requirement: Local deployment consumes compatibility evidence levels

The local deployment SHALL separate static architectural validation, configuration validation, conventional-runtime verification, rootless runtime verification, and Docker Desktop runtime verification. The absence of a runtime environment SHALL NOT be represented as successful runtime verification.

#### Scenario: Static validation only

- **WHEN** only static tests and configuration checks are available
- **THEN** the recorded result identifies static and configuration validation only and makes no runtime compatibility claim

#### Scenario: Rootless runtime unavailable

- **WHEN** no Docker Rootless daemon is available
- **THEN** rootless runtime verification is recorded as pending or unavailable rather than successful

#### Scenario: Failed runtime test versus unavailable environment

- **WHEN** a runtime test runs and fails
- **THEN** the failure is recorded as a failed runtime test and is not reported as an unavailable environment

#### Scenario: Claiming runtime compatibility

- **WHEN** the deployment claims compatibility with a runtime profile
- **THEN** recorded runtime evidence covers service startup, health, initialization, persistence, and the applicable integration tests for that profile

### Requirement: Local deployment consumes the canonical RabbitMQ contract

The local deployment SHALL consume the RabbitMQ contract owned by `local-messaging-environment`, including image reference and digest, durable volume, cookie ownership and permissions, process identity, entrypoint and initialization behavior, health semantics, operational commands, internal network connectivity, loopback-only host access, and integration-test reliability, without maintaining a second digest.

#### Scenario: Mapping broker requirements

- **WHEN** the deployment plan is reviewed
- **THEN** each applicable RabbitMQ requirement is mapped to `local-messaging-environment` and the deployment references the canonical image digest rather than a second digest

#### Scenario: Aligning the broker service

- **WHEN** the standalone deployment broker is reconciled with the canonical contract
- **THEN** it uses the canonical image and digest, named volume, process identity, entrypoint and initialization behavior, and health semantics

#### Scenario: Preserving broker ownership

- **WHEN** the deployment specifies RabbitMQ behavior
- **THEN** it references the canonical requirements instead of redefining them

#### Scenario: Running host integration tests

- **WHEN** local integration tests require broker access
- **THEN** they use the canonical loopback AMQP and management access contract

### Requirement: Local deployment records per-profile runtime evidence

The local deployment SHALL record runtime evidence separately for each claimed profile under the `deployment-and-operations` evidence levels. Evidence SHALL cover service startup, health, initialization, persistence, and applicable integration tests, and unavailable profiles SHALL remain pending rather than successful.

#### Scenario: Recording static and configuration evidence

- **WHEN** the deployment alignment is validated statically
- **THEN** the recorded evidence identifies static and configuration validation only and does not claim runtime compatibility

#### Scenario: Recording conventional runtime evidence

- **WHEN** a conventional Docker Engine environment is available
- **THEN** evidence covers the applicable service startup, health, initialization, persistence, and integration checks for that profile

#### Scenario: Recording rootless runtime evidence

- **WHEN** a Docker Rootless environment is available
- **THEN** evidence additionally covers cookie ownership, subordinate UID/GID mapping, cgroup delegation, and actual resource-limit enforcement

#### Scenario: Recording Docker Desktop runtime evidence

- **WHEN** a Docker Desktop environment is available
- **THEN** evidence covers the applicable platform-specific volume, networking, and service checks

#### Scenario: Unavailable profile remains pending

- **WHEN** a runtime profile cannot be tested
- **THEN** its evidence remains pending rather than successful
