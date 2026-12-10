# configuration-profile-registry Specification

## Purpose

Defines a shared Control Plane registry of typed, immutable, versioned configuration profiles and the pinned selection references that projects use, so configuration and policy meaning cannot change silently.

## Requirements

### Requirement: Shared registry ownership

The Control Plane SHALL own the configuration profile registry as a shared capability that defines, validates, versions, and resolves profiles for all projects.

#### Scenario: One registry for all projects

- **WHEN** multiple projects select profiles
- **THEN** they resolve against the same authoritative registry

#### Scenario: Registry is not project-owned

- **WHEN** a project is removed
- **THEN** shared profile definitions are not deleted with it

### Requirement: Profile identity and type

Each profile SHALL have a stable identity and an explicit type drawn from the supported profile categories.

#### Scenario: Addressing a profile

- **WHEN** an operator defines a profile
- **THEN** the registry assigns it a stable identity and records its type

#### Scenario: Unknown type

- **WHEN** a profile declares a type outside the supported categories
- **THEN** the registry rejects it

### Requirement: Supported profile categories

The registry SHALL support at least the specification framework, agent/orchestrator runtime, execution environment, and authorization policy categories, and SHALL allow additional categories only when a Foundation or implementation requirement justifies them.

#### Scenario: Required categories

- **WHEN** the initial registry is defined
- **THEN** it supports specification framework, agent/orchestrator runtime, execution environment, and authorization policy profiles

#### Scenario: Justifying a new category

- **WHEN** a new profile category is introduced
- **THEN** the change introducing it states the requirement that justifies it

### Requirement: Immutable versioned definitions

Profile definitions SHALL be immutable once published and SHALL carry an explicit version; changing a definition SHALL require publishing a new version.

#### Scenario: Publishing a version

- **WHEN** a profile definition is published
- **THEN** it is fixed for that version and cannot be edited in place

#### Scenario: Changing a published profile

- **WHEN** an operator needs different behavior from a published profile
- **THEN** the operator publishes a new version rather than mutating the existing one

### Requirement: Profile schema and validation

Each profile category SHALL define a schema, and the registry SHALL validate a profile definition against its category schema before it becomes resolvable.

#### Scenario: Valid definition

- **WHEN** a profile definition matches its category schema
- **THEN** the registry accepts and publishes it

#### Scenario: Invalid definition

- **WHEN** a profile definition violates its category schema
- **THEN** the registry rejects it and reports the invalid fields

### Requirement: Version resolution

A profile reference SHALL resolve to a known, valid, published profile version, and the registry SHALL fail closed when it does not.

#### Scenario: Resolving a reference

- **WHEN** a project reference names a known published profile version
- **THEN** the registry resolves it to that exact version's definition

#### Scenario: Unresolvable reference

- **WHEN** a reference names a missing, unknown, or invalid profile version
- **THEN** resolution fails and reports that the reference is invalid

### Requirement: Compatibility requirements

Profiles SHALL declare compatibility information, and the registry SHALL reject a selection whose declared compatibility is not satisfied by the requesting context.

#### Scenario: Compatible selection

- **WHEN** a selection's declared compatibility is satisfied
- **THEN** the registry treats the selection as valid

#### Scenario: Incompatible selection

- **WHEN** a selection is incompatible with the requesting context
- **THEN** the registry rejects it rather than resolving it

### Requirement: Availability and deprecation

Deprecating a profile version SHALL NOT invalidate existing pinned selections or historical executions, and deprecation SHALL NOT silently replace a pinned version.

#### Scenario: Pinned deprecated version

- **WHEN** a project references a deprecated but pinned profile version
- **THEN** the registry still resolves that exact version for existing configuration and history

#### Scenario: No silent replacement

- **WHEN** a profile version is deprecated or a newer version is published
- **THEN** existing selections are not automatically upgraded

### Requirement: Pinned project selection references

Project configuration SHALL reference profiles by type, profile identity, and explicit version, and SHALL NOT use a floating "latest" reference.

#### Scenario: Pinned selection

- **WHEN** a project selects a profile
- **THEN** the stored reference includes the profile type, identity, and exact version

#### Scenario: Floating reference rejected

- **WHEN** a selection does not pin an explicit version
- **THEN** the registry rejects it

### Requirement: No silent meaning change

Updating a profile SHALL NOT change the meaning of existing project configurations that pinned an earlier version.

#### Scenario: Update preserves existing behavior

- **WHEN** the registry gains a new profile version or a definition is deprecated
- **THEN** projects pinned to prior versions keep their prior resolved meaning

### Requirement: Not arbitrary runtime configuration

The registry SHALL be limited to typed, schema-validated profiles and SHALL NOT become an unrestricted store for arbitrary runtime configuration or secret values.

#### Scenario: Arbitrary configuration rejected

- **WHEN** a definition supplies untyped or schema-invalid configuration
- **THEN** the registry rejects it

#### Scenario: Secret values excluded

- **WHEN** a profile would contain a secret value
- **THEN** the registry rejects it and requires a non-secret reference instead

### Requirement: Provider neutrality

The registry SHALL NOT couple profile definitions or selection references to Hermes or any specific execution provider.

#### Scenario: Replacing a provider

- **WHEN** a project selects a different provider within a profile category
- **THEN** the registry contract does not depend on provider-specific concepts
