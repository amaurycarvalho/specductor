# Proposal

## Why

SpecDuctor needs a first GitHub integration so issues and pull requests link to platform work, but the foundation forbids letting Git state substitute for specification or platform lifecycle state. Without an explicit integration, labels and pull requests could be mistaken for governed status, and the integration could request excessive permissions.

## What Changes

- Introduce the `github-integration` capability.
- Link Git issues and pull requests to specification and execution records as external references.
- Keep specification and platform lifecycle authoritative over Git state.
- Request only the minimum scopes documented in `docs/misc/github-integration-permissions.md`.
- Report governed status back to GitHub without making GitHub authoritative.

## Capabilities

### New Capabilities

- `github-integration`: Links GitHub issues and pull requests to project records and reports governed status while preserving specification and platform authority.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for the initial GitHub integration. It depends on `add-project-registration` and `add-control-plane-orchestration` and uses the permission and evidence policy in `docs/misc/github-integration-permissions.md`.
