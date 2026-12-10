# Proposal

## Why

`add-project-registration` requires projects to reference configuration and policy profiles by typed, pinned version, but no capability defines where profiles are stored, validated, versioned, or resolved. Without an owning registry, registration cannot fail closed on missing or inconsistent references, and a profile update could silently change the meaning of an existing project.

## What Changes

- Introduce the `configuration-profile-registry` capability as a shared Control Plane capability.
- Define profile identity and type, and the profile categories the platform supports.
- Define immutable, explicitly versioned profile definitions with validation rules.
- Define profile version resolution and compatibility requirements.
- Define availability and deprecation semantics that never silently replace a pinned version.
- Define the typed selection reference projects use to pin a specific profile version.
- Require project configuration to reference explicit, resolvable profile versions and to fail closed when a reference is missing or inconsistent.
- Keep the registry provider-neutral and prevent it from becoming an unrestricted mechanism for arbitrary runtime configuration.

## Capabilities

### New Capabilities

- `configuration-profile-registry`: Defines the shared registry of typed, immutable, versioned configuration profiles and the pinned selection references that projects use, including validation, compatibility, availability, and deprecation semantics.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for the shared profile registry. `add-project-registration` depends on it to validate pinned profile references, and `add-control-plane-orchestration` consumes the resolved profiles when authorizing and dispatching executions. Initial required categories are specification framework, agent/orchestrator runtime, execution environment, and authorization policy. The registry is not coupled to Hermes or any specific provider and does not store secret values.
