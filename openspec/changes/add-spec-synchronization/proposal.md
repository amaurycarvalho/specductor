# Proposal

## Why

The foundation requires `openspec/specs/` to contain exclusively behavior already merged into `main` and to be synchronized by a deterministic post-merge flow. Without an implementation, manual synchronization could run before merge or from an unmerged branch, making main specifications claim behavior that does not exist. The SDD lifecycle, framework replaceability, phase authorization, archival, and traceability boundaries also need explicit ownership so that GitHub labels or framework commands are not mistaken for platform authorization.

## What Changes

- Introduce the `specification-synchronization` capability.
- Define the framework-neutral SDD lifecycle and how it relates to the platform execution and governance lifecycle, with `explore -> propose -> apply -> verify -> archive` for the initial OpenSpec integration.
- Keep the specification framework configurable and replaceable.
- Require Control Plane authorization for SDD phase transitions rather than GitHub labels or framework commands.
- Distinguish specification archival from final delivery completion and define archival prerequisites.
- Preserve traceability across execution requests, specifications, commits, pull requests, verification, integration, and archival.
- Define a deterministic post-merge workflow that synchronizes accepted deltas after a squash merge into `main`.
- Keep unmerged behavior in change deltas only.
- Define failure reporting and recovery so a failed sync cannot leave specs inconsistent with main.

## Capabilities

### New Capabilities

- `specification-synchronization`: Defines the SDD lifecycle, framework replaceability, phase authorization, archival boundaries, traceability, and deterministic post-merge synchronization of merged change deltas into `openspec/specs/`.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for the SDD lifecycle and post-merge workflow. It implements the `spec-driven-execution` post-merge requirement and the `CONTRIBUTING.md` synchronization guidance, and it is referenced by `add-github-governance-integration` and `add-contribution-workflow-enforcement` for archival and specification authority. It resolves the specification-framework profile selection through `add-configuration-profile-registry`.
