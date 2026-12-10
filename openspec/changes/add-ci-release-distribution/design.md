# Design

## Context

The foundation requires versioned `linux/amd64` and `linux/arm64` platform images, distinct deployment bundles, validation separated from publication, and release traceability. `docs/misc/versioning-policy.md` defines versions and `docs/misc/github-integration-permissions.md` defines maturity-gated evidence. This change implements the workflows.

This change is the primary owner of platform and execution images, the deployment bundle, CI/CD, GHCR distribution, multi-architecture releases, provenance, and SBOM policy.

## Goals / Non-Goals

**Goals:**

- Separate pull-request validation from stable release publication.
- Build and publish multi-architecture platform images with tags and digests.
- Publish versioned execution-environment images and deployment bundles as distinct assets.
- Treat PostgreSQL and RabbitMQ as version-pinned external infrastructure dependencies rather than embedded components.
- Record traceability and maturity-gated supply-chain evidence.
- Support reproducible and traceable releases.

**Non-Goals:**

- Define the deployment profile itself, which belongs to the local-deployment change.
- Publish stable assets from pull-request branches.
- Require native Windows or macOS platform images.
- Require all supply-chain evidence immediately.

## Decisions

### 1. Three deliverables are distinct

The distribution architecture distinguishes:

1. **Platform image:** the SpecDuctor Control Plane and its platform services.
2. **Execution images:** versioned images containing the tools and runtimes required by execution environments.
3. **External infrastructure dependencies:** PostgreSQL and RabbitMQ, supplied as separate version-pinned services and not embedded in the platform image.
4. **Deployment bundle:** Docker Compose configuration, templates, and operational instructions that reference the pinned external dependencies.

Platform, execution-environment, and bundle versions are tracked separately per `docs/misc/versioning-policy.md`. The deployment bundle records the required RabbitMQ version and the platform release documents the compatibility expectation between the platform and that broker version.

### 2. Validation and release are separate workflows

Pull-request workflows build, test, lint, and validate but push only ephemeral or no images. Main-branch integration workflows validate merged changes but do not mint stable releases. Only a release workflow triggered from `main` publishes stable images and bundles. This prevents a passing pull request or an integration run from minting a release.

### 3. One multi-architecture platform image, digest-addressed

A single release builds `linux/amd64` and `linux/arm64` and publishes a multi-architecture image under `ghcr.io/<owner>/specductor` with a version tag and digest. `latest`, `stable`, and development tags are pointers; the version tag and digest are the reproducible reference. Windows and macOS users are supported through compatible Linux-container runtimes such as Docker Desktop, not through native Windows or macOS platform images.

### 4. Execution images are versioned and traceable

Execution images are built and published as distinct, versioned images with their own digests and a declared platform-contract version. The release record associates the execution image digests used by a release with the platform release and source revision, rather than assuming they share the platform version.

### 5. Bundles are release assets

The release workflow assembles the deployment bundle from the versioned Compose files and configuration template and publishes it with the release. The bundle version is recorded with the platform image digest.

### 6. Traceability is a release record

The release record links version, source revision, platform image digests per architecture, execution image digests, bundle version, and the required external infrastructure versions, including PostgreSQL and RabbitMQ. Supply-chain evidence attaches to the same record in maturity order.

### 7. Evidence is maturity-gated

Build provenance, SBOM, vulnerability scanning, image signing where supported, and release artifacts are added in the order defined by policy, so early releases remain shippable while the pipeline matures. Each gate states what it requires.

### 8. The official registry is GHCR

The initial official image distribution target is GitHub Container Registry under `ghcr.io/<owner>/specductor`, with execution images published under an owner-scoped GHCR path. Release artifacts and deployment bundles are distributed with the release record so an operator can obtain everything without cloning source.

### 9. External dependencies are pinned, not embedded

The release and deployment bundle reference a compatible, version-pinned RabbitMQ image or configuration and a version-pinned PostgreSQL service. RabbitMQ is an external infrastructure dependency, not part of the SpecDuctor Platform Image. A separate custom RabbitMQ image is not required unless a concrete requirement justifies it. Release documentation covers the compatibility expectations between the platform version and its required RabbitMQ version.

## Workflow outline

1. **Pull request:** checkout, build, test, lint, validate specs; no stable push.
2. **Main integration:** validate the merged state; no stable publication.
3. **Release:** triggered from `main`; build both architectures; build and publish execution images; push versioned platform image; assemble bundle; record release metadata; attach available evidence; publish.

## Failure behavior

- A failed architecture build fails the release rather than publishing a partial multi-architecture tag.
- A failed validation blocks the merge, not the release.
- Missing required evidence at an enabled maturity gate fails the release.
- A failed bundle assembly prevents publishing a release without deployment assets.

## Risks / Trade-offs

- [Accidental stable publish from a branch] → Restrict release credentials to the release workflow on `main`.
- [Tag drift] → Derive immutable tags from the version and commit; keep pointers separate.
- [Evidence churn] → Gate evidence by policy maturity and record which gate applies.
- [Execution image drift] → Version and record execution image digests per release.
- [Desktop platform confusion] → Support Windows and macOS through Linux-container runtimes, not native platform images.
- [Broker embedded in the platform image] → Keep RabbitMQ an external, version-pinned dependency referenced by the bundle.
- [Platform and broker drift] → Record the required RabbitMQ version in the release record and document compatibility.

## Migration Plan

1. Add pull-request validation with no publication.
2. Add main-branch integration validation without stable publication.
3. Add multi-architecture platform build and versioned image publication.
4. Add execution image build and publication.
5. Add bundle assembly and release metadata, including pinned PostgreSQL and RabbitMQ dependency versions.
6. Enable supply-chain evidence gates in order.
