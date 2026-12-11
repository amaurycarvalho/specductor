# Spec Delta

## Purpose

Adds host privilege independence and unprivileged platform service containment to the platform security-governance contract.

## ADDED Requirements

### Requirement: Host privilege independence

SpecDuctor SHALL operate without host-level administrative privileges. Project commands and installation procedures SHALL NOT require `sudo`, and privileged `docker` group membership SHALL NOT be mandatory. SpecDuctor MAY rely on an authorized container runtime daemon. Documentation SHALL identify root-equivalent socket access and the non-privileged runtime option.

#### Scenario: Ordinary user with Docker Rootless

- **WHEN** an ordinary Linux user has access to a running Docker Rootless daemon and the project dependencies are installed
- **THEN** the user can run the documented project commands without `sudo` and without `docker` group membership

#### Scenario: Authorized conventional Docker runtime

- **WHEN** a user has an explicitly authorized connection to a conventional Docker Engine daemon
- **THEN** project commands use that connection without adding project-level privilege escalation

#### Scenario: Documenting root-equivalent socket access

- **WHEN** documentation describes conventional Docker socket access
- **THEN** it states that such access can be root-equivalent and identifies Docker Rootless or an equivalent user-managed runtime as the non-privileged option

### Requirement: No automatic host security changes

SpecDuctor SHALL NOT automatically modify host permissions, groups, daemon configuration, or security settings. An operation that cannot proceed with the current daemon access SHALL fail with guidance rather than change host security.

#### Scenario: No automatic host security changes

- **WHEN** SpecDuctor is installed, configured, or run
- **THEN** it does not automatically change host permissions, groups, daemon configuration, or security settings

#### Scenario: Insufficient daemon access

- **WHEN** an operation requires daemon access the current user does not have
- **THEN** the operation fails and points to supported access configuration instead of changing host security

### Requirement: Host privilege exception governance

An exception to host privilege independence SHALL require a documented justification, explicit scope and affected components or environments, documented operational consequences, approval by an authorized decision-maker, and documented evaluation of less-privileged alternatives. An exception SHALL NOT be treated as a default deployment assumption.

#### Scenario: Requesting an exception

- **WHEN** an exception to host privilege independence is proposed
- **THEN** the proposal records its justification, scope, affected components or environments, operational consequences, less-privileged alternatives evaluated, and authorized approval

#### Scenario: Unapproved exception

- **WHEN** no authorized approval exists for a proposed exception
- **THEN** the platform does not treat the exception as permitted

#### Scenario: Default deployment assumption

- **WHEN** the platform is deployed without an explicitly approved exception
- **THEN** host privilege independence remains the required default

### Requirement: Unprivileged platform service containers

Platform service containers and local support services SHALL NOT run in privileged mode, mount the Docker socket, add unnecessary host capabilities, or inject host-specific UID/GID values. They SHALL retain their intended network, volume, and capability boundaries.

#### Scenario: Inspecting a platform service definition

- **WHEN** a reviewer inspects a platform service or local support service definition
- **THEN** it has no privileged mode, Docker socket mount, unnecessary host capability, or host-specific UID/GID injection

#### Scenario: Preserving service isolation

- **WHEN** a platform service is added or changed
- **THEN** it retains its intended network, volume, and capability boundaries and does not gain host-equivalent access

### Requirement: Official image privilege handling

The platform SHALL preserve official image entrypoints and their documented privilege-dropping behavior. An entrypoint MAY bootstrap as the container's root identity when required, but application services SHALL run as their intended non-root identities when the image supports it.

#### Scenario: Bootstrap followed by privilege drop

- **WHEN** an official image entrypoint starts as the container root identity to initialize state or drop privileges
- **THEN** the long-running application process runs as its intended non-root container identity and does not require host root

#### Scenario: Host identity independence

- **WHEN** a service uses named-volume storage across hosts with different user ID mappings
- **THEN** the service relies on container identities and runtime-managed storage rather than host-specific UID/GID values
