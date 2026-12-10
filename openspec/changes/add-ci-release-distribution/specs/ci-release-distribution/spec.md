# Spec Delta

## Purpose

Defines CI validation and traceable release distribution of multi-architecture platform images and deployment bundles.

## ADDED Requirements

### Requirement: Validation does not publish

Pull-request CI SHALL run validation and SHALL NOT publish stable production images or deployment bundles solely because a pull-request run succeeds.

#### Scenario: Validating a pull request

- **WHEN** a pull request is opened or updated
- **THEN** CI runs configured validation and publishes no stable release assets

### Requirement: Versioned platform images

Releases SHALL publish `ghcr.io/<owner>/specductor` platform images with version-specific tags and digests so a release is selectable without relying on `latest`.

#### Scenario: Selecting an image

- **WHEN** an operator deploys a supported release
- **THEN** they can select a documented version tag and digest for the platform image

### Requirement: Multiple Linux architectures

Releases SHALL publish `linux/amd64` and `linux/arm64` platform images.

#### Scenario: Pulling on ARM64

- **WHEN** an operator on an ARM64 host selects a release tag
- **THEN** the distribution provides a compatible `linux/arm64` image variant

### Requirement: Deployment bundles

Releases SHALL publish deployment bundles as assets distinct from platform and execution-environment images.

#### Scenario: Obtaining deployment assets

- **WHEN** an operator selects a release
- **THEN** they can obtain the matching deployment bundle without cloning source

### Requirement: Release traceability

Each release SHALL associate platform image digests and deployment-bundle versions with the release version and source revision.

#### Scenario: Reviewing a release

- **WHEN** an auditor reviews a published release
- **THEN** the release record links its image digest and bundle version to the source revision

### Requirement: Maturity-gated supply-chain evidence

The release policy SHALL require provenance, SBOM, vulnerability-scan, and signing evidence in a defined maturity order.

#### Scenario: Producing evidence

- **WHEN** a release is published after the policy gate is enabled
- **THEN** the release includes the required supply-chain evidence for its maturity stage
