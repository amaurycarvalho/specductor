# Proposal

## Why

The archived `add-project-registration` change defined project lifecycle states and default visibility, but its normative specification does not make `archived` projects explicitly read-only or distinguish ordinary project lookup from privileged administrative and audit lookup. Without this refinement, application operations could mutate an archived project's identity, configuration, or associations, and ordinary lookups could disclose archived or removed projects. Leaving `suspended` undefined by proximity to `archived` also risks treating the two states as equivalent.

## What Changes

- Add a normative requirement that `archived` projects are read-only except for the lifecycle transitions explicitly allowed from `archived`.
- Enumerate prohibited mutations, including rename, profile selection changes, repository association, and standalone repository de-association.
- Clarify that `suspended` blocks new executions but is not read-only, so mutations there are governed by authorization and normal guards rather than lifecycle immutability.
- Require archived read-only enforcement at the application and domain boundary, not only at a transport or presentation layer.
- Distinguish ordinary project lookup from privileged administrative and audit lookup so ordinary lookup excludes `archived` and `removed` projects.
- Reference the Control Plane authorization boundary for privileged lookup and reject arbitrary caller-supplied access-scope parameters, without implementing authentication or IAM.
- Add implementation tasks and tests; none are marked complete.

## Capabilities

### Modified Capabilities

- `project-registration`: Adds archived read-only lifecycle enforcement, clarifies `suspended` semantics, distinguishes ordinary from privileged project lookup, and enforces a trusted authorization decision before privileged access.
- `platform-security-governance`: Defines the trusted authorization boundary for privileged administrative and audit project lookup.

## Impact

This change refines the `project-registration` capability owned historically by the archived `add-project-registration` change and adds the authorization contract for privileged lookup to `platform-security-governance`. Project registration consumes the Control Plane authorization decision and does not authenticate actors or implement IAM. The dependency is project-registration toward the Control Plane security-governance authorization contract only; it does not introduce a reverse dependency toward orchestration or provisioning and introduces no execution, messaging, or persistence concepts. It does not modify the archived change.
