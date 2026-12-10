# Spec Delta

## Purpose

Defines CI validation and traceable release distribution of multi-architecture platform images, execution images, and deployment bundles.

## ADDED Requirements

### Requirement: Validation does not publish

Pull-request CI SHALL run validation and SHALL NOT publish stable production images or deployment bundles solely because a pull-request run succeeds.

#### Scenario: Validating a pull request

- **WHEN** a pull request is opened or updated
- **THEN** CI runs configured validation and publishes no stable release assets

### Requirement: Separate validation, integration, and release workflows

The project SHALL distinguish pull-request validation workflows, main-branch integration workflows, and stable release workflows, and SHALL publish stable images only through the release process.

#### Scenario: Running main-branch integration

- **WHEN** a change is merged into `main`
- **THEN** integration validation runs without minting a stable release

#### Scenario: Publishing a stable release

- **WHEN** a stable release is produced
- **THEN** it is published only by the release workflow, not by a pull-request or integration run

### Requirement: Official registry target

The release process SHALL publish official platform images under `ghcr.io/<owner>/specductor` with version-specific tags and immutable digests.

#### Scenario: Selecting an image

- **WHEN** an operator deploys a supported release
- **THEN** they can select a documented version tag and digest for the platform image under `ghcr.io/<owner>/specductor`

### Requirement: Versioned platform images

Releases SHALL publish platform images with version-specific tags and digests so a release is selectable without relying on `latest`.

#### Scenario: Reproducible deployment reference

- **WHEN** an operator records a deployment
- **THEN** the version tag and digest identify the immutable platform image

### Requirement: Multiple Linux architectures

Releases SHALL publish `linux/amd64` and `linux/arm64` platform images, and Windows and macOS users SHALL be supported through compatible Linux-container runtimes rather than native platform images.

#### Scenario: Pulling on ARM64

- **WHEN** an operator on an ARM64 host selects a release tag
- **THEN** the distribution provides a compatible `linux/arm64` image variant

#### Scenario: Using Docker Desktop

- **WHEN** a Windows or macOS user selects a release
- **THEN** they run the Linux platform image through a compatible Linux-container runtime without requiring a native Windows or macOS platform image

### Requirement: Versioned execution images

Releases SHALL publish execution-environment images as versioned artifacts distinct from the platform image, with their own digests and a declared platform-contract version.

#### Scenario: Selecting an execution image

- **WHEN** a release includes an execution environment
- **THEN** its execution image has a version tag, digest, and declared compatible platform-contract version

### Requirement: Deployment bundles

Releases SHALL publish deployment bundles as assets distinct from platform and execution-environment images.

#### Scenario: Obtaining deployment assets

- **WHEN** an operator selects a release
- **THEN** they can obtain the matching deployment bundle without cloning source

### Requirement: Release traceability

Each release SHALL associate platform image digests, execution image digests, and deployment-bundle versions with the release version and source revision.

#### Scenario: Reviewing a release

- **WHEN** an auditor reviews a published release
- **THEN** the release record links its platform and execution image digests and bundle version to the source revision

### Requirement: Maturity-gated supply-chain evidence

The release policy SHALL require build provenance, SBOM, vulnerability-scan, and image-signing evidence where supported in a defined maturity order, and SHALL publish the release artifacts and deployment bundle with the release.

#### Scenario: Producing evidence

- **WHEN** a release is published after the policy gate is enabled
- **THEN** the release includes the required supply-chain evidence for its maturity stage and its release artifacts

### Requirement: Reproducible releases

The release process SHALL produce reproducible and traceable releases from a version tag and source revision so the same inputs yield the same release assets.

#### Scenario: Rebuilding a release

- **WHEN** the release process runs from the same version tag and source revision
- **THEN** it produces the same platform and execution image digests and bundle version
