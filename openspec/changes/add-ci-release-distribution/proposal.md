# Proposal

## Why

SpecDuctor must publish runnable, traceable releases without letting pull-request validation publish stable assets. The foundation defines the release requirements but no workflow, so early pipelines could confuse validation with release, omit execution images, publish untraceable artifacts, or assume native Windows and macOS images.

## What Changes

- Introduce the `ci-release-distribution` capability.
- Distinguish the platform image, versioned execution images, external infrastructure dependencies (PostgreSQL and RabbitMQ), and the deployment bundle.
- Treat RabbitMQ as a version-pinned external dependency referenced by the deployment bundle rather than embedded in the platform image.
- Define pull-request validation, main-branch integration, and stable release workflows, with stable publication only through the release process.
- Define release publication of versioned `linux/amd64` and `linux/arm64` platform images, execution images, digests, and deployment bundles under `ghcr.io/<owner>/specductor`.
- Support Windows and macOS users through compatible Linux-container runtimes rather than native platform images.
- Record the required RabbitMQ version in the release record and document platform-to-broker compatibility expectations.
- Define the CI/CD and registry profile category through the shared `add-configuration-profile-registry`.
- Define release traceability to source revision and version with maturity-gated supply-chain evidence, including build provenance, SBOM, vulnerability scanning, and signing where supported.

## Capabilities

### New Capabilities

- `ci-release-distribution`: Defines separation of validation, integration, and release; multi-architecture platform and execution image distribution; deployment bundles; and release traceability.

### Modified Capabilities

None.

## Impact

This change adds a capability specification, design, and implementation tasks for CI and release distribution. It depends on `add-local-compose-deployment` for the deployment bundle and uses `docs/misc/versioning-policy.md` and `docs/misc/github-integration-permissions.md`.
