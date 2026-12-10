# Proposal

## Why

SpecDuctor must publish runnable, traceable releases without letting pull-request validation publish stable assets. The foundation defines the release requirements but no workflow, so early pipelines could confuse validation with release or publish untraceable artifacts.

## What Changes

- Introduce the `ci-release-distribution` capability.
- Define pull-request validation that never publishes stable assets.
- Define release publication of versioned `linux/amd64` and `linux/arm64` platform images, digests, and deployment bundles.
- Define release traceability to source revision and version with maturity-gated supply-chain evidence.

## Capabilities

### New Capabilities

- `ci-release-distribution`: Defines separation of validation and publication, multi-architecture image distribution, deployment bundles, and release traceability.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for CI and release distribution. It depends on `add-local-compose-deployment` for the deployment bundle and uses `docs/misc/versioning-policy.md` and `docs/misc/github-integration-permissions.md`.
