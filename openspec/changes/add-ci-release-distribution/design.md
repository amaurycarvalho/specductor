# Design

## Context

The foundation requires versioned `linux/amd64` and `linux/arm64` platform images, distinct deployment bundles, validation separated from publication, and release traceability. `docs/misc/versioning-policy.md` defines versions and `docs/misc/github-integration-permissions.md` defines maturity-gated evidence. This change implements the workflows.

## Goals / Non-Goals

**Goals:**

- Separate pull-request validation from stable release publication.
- Build and publish multi-architecture platform images with tags and digests.
- Publish deployment bundles as distinct assets.
- Record traceability and maturity-gated evidence.

**Non-Goals:**

- Define the deployment profile itself, which belongs to the local-deployment change.
- Publish stable assets from pull-request branches.
- Require all supply-chain evidence immediately.

## Decisions

### 1. Validation and release are separate workflows

Pull-request workflows build, test, lint, and validate but push only ephemeral or no images. Only a release workflow triggered from `main` publishes stable images and bundles. This prevents a passing pull request from minting a release.

### 2. One multi-architecture image, digest-addressed

A single release builds `linux/amd64` and `linux/arm64` and publishes a multi-architecture image with a version tag and digest. `latest`, `stable`, and development tags are pointers; the version tag and digest are the reproducible reference.

### 3. Bundles are release assets

The release workflow assembles the deployment bundle from the versioned Compose files and configuration template and publishes it with the release. The bundle version is recorded with the image digest.

### 4. Traceability is a release record

The release record links version, source revision, image digests per architecture, and bundle version. Supply-chain evidence attaches to the same record in maturity order.

### 5. Evidence is maturity-gated

Provenance, SBOM, vulnerability scanning, and signing are added in the order defined by policy, so early releases remain shippable while the pipeline matures. Each gate states what it requires.

## Workflow outline

1. **Pull request:** checkout, build, test, lint, validate specs; no stable push.
2. **Release:** triggered from `main`; build both architectures; push versioned image; assemble bundle; record release metadata; attach available evidence; publish.

## Failure behavior

- A failed architecture build fails the release rather than publishing a partial multi-architecture tag.
- A failed validation blocks the merge, not the release.
- Missing required evidence at an enabled maturity gate fails the release.
- A failed bundle assembly prevents publishing a release without deployment assets.

## Risks / Trade-offs

- [Accidental stable publish from a branch] → Restrict release credentials to the release workflow on `main`.
- [Tag drift] → Derive immutable tags from the version and commit; keep pointers separate.
- [Evidence churn] → Gate evidence by policy maturity and record which gate applies.

## Migration Plan

1. Add pull-request validation with no publication.
2. Add multi-architecture build and versioned image publication.
3. Add bundle assembly and release metadata.
4. Enable supply-chain evidence gates in order.
