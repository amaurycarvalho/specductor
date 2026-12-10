# Proposal

## Why

The foundation requires `openspec/specs/` to contain exclusively behavior already merged into `main` and to be synchronized by a deterministic post-merge flow. Without an implementation, manual synchronization could run before merge or from an unmerged branch, making main specifications claim behavior that does not exist.

## What Changes

- Introduce the `specification-synchronization` capability.
- Define a deterministic post-merge workflow that synchronizes accepted deltas after a squash merge into `main`.
- Keep unmerged behavior in change deltas only.
- Define failure reporting and recovery so a failed sync cannot leave specs inconsistent with main.

## Capabilities

### New Capabilities

- `specification-synchronization`: Defines deterministic post-merge synchronization of merged change deltas into `openspec/specs/`.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for the post-merge workflow. It implements the `spec-driven-execution` post-merge requirement and the `CONTRIBUTING.md` synchronization guidance.
