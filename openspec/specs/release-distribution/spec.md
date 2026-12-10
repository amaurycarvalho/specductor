# release-distribution Specification

## Purpose

Defines verifiable platform, execution-environment, and deployment distribution for running SpecDuctor without cloning its source repository.

## Requirements

### Requirement: Distinct release assets

The release process SHALL distinguish SpecDuctor platform images, execution-environment images, and deployment bundles containing Docker Compose files and configuration templates. Published releases SHALL include the deployment assets needed to run the selected release without cloning the source repository.

#### Scenario: Deploying a published release

- **WHEN** an operator selects a supported SpecDuctor release
- **THEN** the operator can obtain its platform image and matching deployment bundle without retrieving the source repository

### Requirement: Official versioned container distribution

The platform SHALL support official SpecDuctor platform images under `ghcr.io/<owner>/specductor` with version-specific tags and image digests so users can select an immutable release without relying exclusively on `latest`.

#### Scenario: Selecting a release image

- **WHEN** an operator deploys a supported SpecDuctor release
- **THEN** the operator can select a documented version-specific tag and digest for the platform image

### Requirement: Supported container target platforms

The release process SHALL publish Linux platform images for `linux/amd64` and `linux/arm64`; desktop users on Windows and macOS SHALL be supported through a compatible Linux-container runtime.

#### Scenario: Pulling an image on an ARM64 host

- **WHEN** an operator with a compatible Linux ARM64 container runtime selects a released image tag
- **THEN** the distribution provides a compatible `linux/arm64` platform-image variant

### Requirement: Separate validation and publication

The CI/CD process SHALL run validation appropriate to pull requests and SHALL NOT publish stable production images or deployment bundles solely because a pull-request validation run succeeds.

#### Scenario: Validating a pull request

- **WHEN** a pull request is opened or updated
- **THEN** CI executes configured validation without publishing stable production release assets

### Requirement: Release traceability

The release process SHALL associate platform image digests and deployment-bundle versions with release version and source revision, together with available provenance, SBOM, vulnerability-scanning, and signing evidence appropriate to release policy.

#### Scenario: Reviewing a published release

- **WHEN** an operator or auditor reviews a published release
- **THEN** the release record provides source traceability for its platform image and deployment bundle together with the available supply-chain evidence
